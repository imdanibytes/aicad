"""The rf kit's solves (`RfPattern.solve`, `RfPatch.solve`): pure, reading the kernel's view `rf_arrays` (an
`ArrayView` per antenna) and the facets they name (`shift`, `temperature`, `strain`) by name alone: nothing here
imports another kit."""
import itertools
import math
from dataclasses import dataclass

import numpy as np

from aicad.analysis.entity_keys import EntityKey, PartKey, PortKey
from aicad.analysis.facets import AnalysisError
from aicad.analysis.plugin import FacetValue
from aicad.checks import Input
from aicad.kits.rf.array import (
    Array,
    ElementPattern,
    TaperRange,
    beam,
    direction,
    grating_limit,
    ruze,
    wavelength,
)
from aicad.kits.rf.patch import MEASURED_RATIO, resonance, resonance_at


@dataclass(frozen=True)
class ArrayView:
    """What the kernel reads of one antenna: its `freqs` (f_lo, f, f_hi) in Hz, `nx` x `ny` at `dx`, `dy` mm, its
    `element`, `tapers`, `bits`, `feeds` (each element's feed port, x fastest), `rotation` (its frame's axes in world
    coordinates, rows x, y, z: a world vector v is (R·v) in its frame), its board's `board` path, the patch as drawn
    `patch` (L, W, h mm), its substrate's `material`, `er` (with `er_source`) and `tc` (1/K, with `tc_source`, or
    None), and its `feed` (a `PrintedFeed` or `StatedLoss`, None when its losses aren't known)."""

    freqs: tuple
    nx: int
    ny: int
    dx: float
    dy: float
    element: ElementPattern
    tapers: tuple
    bits: int | None
    feeds: tuple
    rotation: tuple
    board: str
    patch: tuple
    material: str
    er: float
    er_source: str
    tc: float | None
    tc_source: str
    feed: object = None

    def taper_pairs(self) -> list:
        """The (along x, along y) tapers to solve, the likely pair first."""
        each = [(t.likely, *t.ends) if isinstance(t, TaperRange) else (t,) for t in self.tapers]
        return list(dict.fromkeys(itertools.product(*each)))

    def array(self, freq: float, steer: tuple, shifts: tuple = (), tapers: tuple | None = None) -> Array:
        tx, ty = tapers or self.taper_pairs()[0]
        return Array(freq, self.nx, self.ny, self.dx, self.dy, self.element, tx, ty, steer, self.bits, shifts)

    def losses(self, freq: float, tapers: tuple) -> tuple:
        """Its feed's (least, likely, most) loss in dB at `freq`; none known: 0, so its gain is the most it can be."""
        if self.feed is None:
            return 0.0, 0.0, 0.0
        arr = self.array(self.freqs[1], (0.0, 0.0), tapers=tapers)
        return self.feed.losses(freq, *arr.lattice(), arr.excitation())


MODEL = Input("model", "array factor x isolated element pattern (no mutual coupling, no scan blindness)", "typical",
              "aicad.kits.rf.array")
UNKNOWN_LOSS = Input("losses", "not stated: its gain is its directivity, the most it can be", "typical",
                     "rf.PatchArray.feed")


def _local(rotation, v) -> tuple:
    r = np.asarray(rotation, dtype=float)
    return tuple(float(x) for x in r @ np.asarray(v, dtype=float))


def _shift_sets(spec: ArrayView, shift) -> list:
    """The element displacements to evaluate (each a tuple of local vec3s): the shift's values, then its band's ends."""
    def gather(pick) -> tuple:
        out = []
        for feed in spec.feeds:
            key = PortKey(feed)
            if key not in shift.values:
                raise AnalysisError(f"rf.pattern(deform=True): {feed} has no shift (its growth gave none): every "
                                    f"element's feed port needs one", path=feed, code="missing-input")
            out.append(_local(spec.rotation, pick(key)))
        return tuple(out)

    sets = [gather(lambda k: shift.values[k])]
    if any(k in shift.bands for k in (PortKey(f) for f in spec.feeds)):
        sets.append(gather(lambda k: shift.bands.get(k, (shift.values[k],) * 2)[0]))
        sets.append(gather(lambda k: shift.bands.get(k, (shift.values[k],) * 2)[1]))
    return sets


def solve_pattern(plugin, view) -> dict:
    key = EntityKey("antenna", plugin.antenna)
    found = view.attribute("rf_arrays").get(key)
    if found is None:
        raise AnalysisError(f"rf.pattern: {plugin.antenna} is no antenna below {plugin.scope}", path=plugin.antenna,
                            source=plugin.source, code="missing-input")
    spec = found[0]
    lo, f0, hi = spec.freqs
    assumed = [MODEL, UNKNOWN_LOSS if spec.feed is None else
               Input("losses", spec.feed.text, "declared", "rf.PatchArray.feed")]
    shifts = [()]
    if "shift" in plugin.reads:
        shift = view.read("shift")
        shifts = _shift_sets(spec, shift)
        assumed.extend(shift.assumed)
    # its phase shifters are set at f0: at the band's ends the beam squints, and its elements' shifts add to that
    freqs = [f0, *sorted({lo, hi} - {f0})]  # the nominal first
    cases = list(itertools.product(freqs, shifts, spec.taper_pairs()))
    runs = [beam(spec.array(f0, plugin.steer, s, t), f) for f, s, t in cases]
    lost = [spec.losses(f, t) for f, _, t in cases]
    nominal = runs[0]
    grid = np.asarray(nominal.grid)
    stack = np.stack([np.asarray(r.grid) for r in runs])

    def table(a) -> tuple:
        return tuple(tuple(float(x) for x in row) for row in a)

    def pair(get) -> tuple:
        vals = np.asarray([get(r) for r in runs], dtype=float)
        return tuple(float(x) for x in get(nominal)), (tuple(float(x) for x in vals.min(0)),
                                                      tuple(float(x) for x in vals.max(0)))

    def scalar(get) -> tuple:
        vals = [get(r) for r in runs]
        return get(nominal), (min(vals), max(vals))

    out = {}
    out["directivity"] = scalar(lambda r: r.gain)
    out["loss"] = lost[0][1], (min(x[0] for x in lost), max(x[2] for x in lost))
    out["gain"] = nominal.gain - lost[0][1], (min(r.gain - x[2] for r, x in zip(runs, lost)),
                                              max(r.gain - x[0] for r, x in zip(runs, lost)))
    out["beamwidth"] = pair(lambda r: r.beamwidth)
    out["sidelobe"] = scalar(lambda r: max(r.sidelobe, -300.0))
    # φ banded about the nominal's, unwrapped (a band across 0° reads -0.2 to 0.3, not 0.3 to 359.8)
    out["pointing"] = pair(lambda r: (r.pointing[0], nominal.pointing[1] + (r.pointing[1] - nominal.pointing[1]
                                                                           + 180.0) % 360.0 - 180.0))
    out["pattern"] = (table(grid), (table(stack.min(0)), table(stack.max(0))))
    return {name: FacetValue({key: val}, plugin.name, {key: plugin.name}, tuple(assumed), bands={key: band})
            for name, (val, band) in out.items()}


def grating_lobe(spec: ArrayView, steer: tuple) -> str | None:
    """Why a grating lobe enters visible space at some frequency of the band, else None: its phase shifters are set at
    the design frequency f0, so at f its beam is at f0/f times the steer's direction cosines, as `solve_pattern` has
    it."""
    u0 = math.sin(math.radians(steer[0])) * math.cos(math.radians(steer[1]))
    v0 = math.sin(math.radians(steer[0])) * math.sin(math.radians(steer[1]))
    for axis, n, d, along, across in (("x", spec.nx, spec.dx, u0, v0), ("y", spec.ny, spec.dy, v0, u0)):
        squint = [(f, spec.freqs[1] / f) for f in spec.freqs]
        limit, f = min((grating_limit(f, along * q, across * q), f) for f, q in squint)
        if n > 1 and d >= limit:
            return (f"its spacing along {axis} ({d:.2f} mm, {d / wavelength(f):.3f}λ at {f / 1e9:g} GHz) lets a "
                    f"grating lobe in at this scan: under {limit:.2f} mm keeps it out")
    return None


def solve_patch(plugin, view) -> dict:
    key = EntityKey("antenna", plugin.antenna)
    found = view.attribute("rf_arrays").get(key)
    if found is None:
        raise AnalysisError(f"rf.patch: {plugin.antenna} is no antenna below {plugin.scope}", path=plugin.antenna,
                            source=plugin.source, code="missing-input")
    spec = found[0]
    length, width, h = spec.patch
    temps = view.read("temperature")
    board = PartKey(spec.board)
    t = temps.of(board)
    t_lo, t_hi = temps.bands.get(board, (t, t))
    tc = spec.tc or 0.0
    assumed = [Input("εr", f"{spec.er:g}", "datasheet" if "data sheet" in spec.er_source else "declared",
                     spec.er_source),
               Input("TCεr", "none known: 0" if spec.tc is None else f"{spec.tc * 1e6:+g} ppm/K",
                     "typical" if spec.tc is None else ("datasheet" if "data sheet" in spec.tc_source else "declared"),
                     spec.tc_source),
               *temps.assumed]
    eps, e_lo, e_hi = 0.0, 0.0, 0.0
    if "strain" in plugin.reads:
        strain = view.read("strain")
        eps = strain.of(board)
        e_lo, e_hi = strain.bands.get(board, (eps, eps))
        assumed.extend(strain.assumed)
        assumed.append(Input("strain's shift", f"{MEASURED_RATIO[0]:.2f} to {MEASURED_RATIO[1]:.2f} of f₀/(1+ε)'s",
                             "measured", "Yi et al., SPIE 2011: 0.73 to 0.79 against 0.92 kHz/µε"))
    f_ref = resonance(length, width, h, spec.er)

    def at(dt: float, e: float) -> float:
        return resonance_at(length, width, h, spec.er, strain=e, tc=tc, dt=dt)

    f = at(t - plugin.t_ref, eps)
    ends = []
    for tt in {t_lo, t, t_hi}:
        thermal = at(tt - plugin.t_ref, 0.0) - f_ref
        for e in {e_lo, eps, e_hi}:
            strained = at(0.0, e) - f_ref
            for ratio in MEASURED_RATIO:
                ends.append(f_ref + thermal + ratio * strained)
    band = (min(ends + [f]) / 1e9, max(ends + [f]) / 1e9)
    return {"f_res": FacetValue({key: f / 1e9}, plugin.name, {key: plugin.name}, tuple(assumed),
                                bands={key: band})}


def moved_report(spec: ArrayView, steer: tuple, shift) -> str:
    """What the elements' shifts did at the design frequency, against the array as drawn: the peak's move, its
    gain at a fixed drive (the peak's power, as Ruze's ratio is), and Ruze's prediction from the shifts' rms along
    the beam once their tilt (a pointing move, not a loss) is fitted out."""
    f0 = spec.freqs[1]
    shifts = _shift_sets(spec, shift)[0]
    drawn = spec.array(f0, steer)
    moved = spec.array(f0, steer, shifts)
    a, b = beam(drawn), beam(moved)
    pa = float(drawn.power(f0, direction(*(math.radians(x) for x in a.pointing))[None, :])[0])
    pb = float(moved.power(f0, direction(*(math.radians(x) for x in b.pointing))[None, :])[0])
    r0 = direction(*(math.radians(x) for x in steer))
    pos = drawn.positions()
    along = np.asarray(shifts, dtype=float) @ r0
    fit = np.column_stack((np.ones(len(pos)), pos[:, 0], pos[:, 1]))
    resid = along - fit @ np.linalg.lstsq(fit, along, rcond=None)[0]
    rms = float(np.sqrt(np.mean(resid ** 2)))
    d_off = math.degrees(math.acos(max(-1.0, min(1.0, float(direction(*(math.radians(x) for x in a.pointing))
                                                            @ direction(*(math.radians(x) for x in b.pointing)))))))
    return (f"moved against drawn at {f0 / 1e9:g} GHz: its peak {d_off:.4f}° away (θ {a.pointing[0]:.4f}° to "
            f"{b.pointing[0]:.4f}°), its gain at a fixed drive {10 * math.log10(pb / pa):+.4f} dB; the shifts' rms "
            f"along the beam {rms * 1e3:.2f} µm once their tilt is fitted out, Ruze's loss for it "
            f"{10 * math.log10(ruze(rms, f0)):+.4f} dB")
