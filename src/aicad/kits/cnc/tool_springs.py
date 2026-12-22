"""A tool tip's springs (R2 spec §1 "The tool end"), for `tip_ok`'s tool end (`aicad.kits.cnc.kernel.tip_tool`): an
end mill out of its nut as a stepped carbide rod, and a spindle's nose as a radial spring at its collet nut, its
stated stiffness or read from its shaft and bearings (a `SpindleShaft`, fab gaps 2026-11-08) by the overhung shaft's
mechanics in `aicad.structure.springs`. Pure."""
import math

from aicad.kits.cnc.tool_data import BALL_BEARINGS
from aicad.cards._core import Source
from aicad.structure.springs import BALL_SOURCE, Band, _cantilever, _n_um, middle, shaft_nose_deflection, weakest


# --- the cutter -----------------------------------------------------------------------------------------------------

MMC_STEPPED = Source("Mitsubishi Materials: an end mill's deflection (the R2 feasibility study)", "the stiff end a "
                     "stepped rod: the exposed shank at its own diameter, the flutes at 0.8·D; the soft end the whole "
                     "stickout at 0.7·D", "maker",
                     url="https://www.mmc-carbide.com/permanent/courses/70/cutting-edge-classification.html",
                     note="derived: MMC's page does not say over what length its 0.7 to 0.8·D applies, and draws a "
                          "4-flute end mill; a dial at the tip settles it")
FEW_FLUTES = Source("the R2 feasibility study, §2.5", "at an illustrative 0.6·D for a 1-flute gullet, the Onsrud "
                    "63-620's whole-stickout term is 56.9µm at 30N", "typical",
                    url="docs/sources/research_notes/Router stiffness and machining rules/"
                        "r2_feasibility.md",
                    note="assumed: Mitsubishi's 0.7·D is a 4-flute end mill's; under 4 flutes the core can be "
                         "thinner, so the soft end takes the study's 0.6·D whatever the count under 4 (a 2- or "
                         "3-flute core sits between); a dial at the tip settles it")
FLUTE_STIFF = 0.8  # x D: the flutes' equivalent diameter at the stiff end (MMC_STEPPED)
WHOLE_SOFT = 0.7  # x D: the whole stickout's at the soft end, 4 flutes or more (MMC_STEPPED)
FEW_SOFT = 0.6  # x D: the whole stickout's at the soft end under 4 flutes (FEW_FLUTES, assumed)
MMC_FLUTES = 4  # the flute count Mitsubishi's figure is drawn on


def cutter(spec, stickout: float, e: float = 600000.0) -> Band:
    """An end mill `stickout` mm out of its nut, as a spring at its tip (rows: along the tool, then two across it): its
    stiff end a stepped rod (the flutes `flute_l` at 0.8·D, the exposed shank at its own diameter), its soft end the
    whole stickout at 0.7·D (`MMC_STEPPED`, a 4-flute end mill's figure), at 0.6·D under 4 flutes (`FEW_FLUTES`,
    assumed: the feasibility study's 1-flute case); E carbide's 600GPa. Across: 3EI/L³-equivalent (1/the tip
    compliance); along EA/L; about its axis GJ/L; its tip's turning EI/L (unloaded at a tip load: no term)."""
    d, shank, flutes = spec.d.value, spec.shank.value, spec.flute_l.value
    count = spec.flutes
    few = count < MMC_FLUTES
    soft_d = (FEW_SOFT if few else WHOLE_SOFT) * d
    area_i = lambda dd: math.pi * dd ** 4 / 64  # noqa: E731
    fluted = min(flutes, stickout)
    stepped = [(fluted, area_i(FLUTE_STIFF * d))] + ([(stickout - fluted, area_i(shank))] if stickout > fluted else [])
    whole = [(stickout, area_i(soft_d))]
    g = e / (2 * 1.22)  # ν 0.22, carbide (assumed, an axial and torsion term the tip load does not load)

    def ends(segs, dd):
        i = area_i(dd)
        k = 1 / _cantilever(e, segs)
        return (e * math.pi * dd * dd / 4 / stickout, k, k, g * 2 * i / stickout, e * i / stickout, e * i / stickout)

    stiff, soft = ends(stepped, FLUTE_STIFF * d), ends(whole, soft_d)
    centre = tuple(middle(a, b) for a, b in zip(stiff, soft))
    n = f"{count} flute{'' if count == 1 else 's'}"
    if few:
        rule = (f"Mitsubishi {FLUTE_STIFF:g}·D stepped, a 4-flute end mill's figure; its {n} whole at "
                f"{FEW_SOFT:g}·D, assumed: the feasibility study's 1-flute core")
    else:
        rule = f"Mitsubishi {WHOLE_SOFT:g} to {FLUTE_STIFF:g}·D, a 4-flute end mill's figure, its {n}"
    words = (f"carbide rod {stickout:.3g}mm out of its nut, stepped (flutes {fluted:.3g}mm at Ø{FLUTE_STIFF * d:.2f}"
             f"{f', shank {stickout - fluted:.3g}mm at Ø{shank:.2f}' if stickout > fluted else ''}) to whole at "
             f"Ø{soft_d:.2f} ({rule}; derived); test: a dial at the tip")
    # under 4 flutes the soft end rests on FEW_FLUTES' assumed 0.6·D: as weak as it
    kind = weakest("derived", FEW_FLUTES.kind) if few else "derived"
    return Band(stiff, centre, soft, kind, words, (MMC_STEPPED,) + ((FEW_FLUTES,) if few else ()))


def cutter_short(spec, stickout: float) -> str:
    """`cutter`'s band in a report's ranked line: its stickout, its soft end's diameter and the rule by flute count."""
    d, count = spec.d.value, spec.flutes
    if count < MMC_FLUTES:
        rule = f"Mitsubishi {FLUTE_STIFF:g}·D; {count} flute{'' if count == 1 else 's'}: {FEW_SOFT:g}·D, assumed"
        soft_d = FEW_SOFT * d
    else:
        rule, soft_d = f"Mitsubishi {WHOLE_SOFT:g} to {FLUTE_STIFF:g}·D", WHOLE_SOFT * d
    return f"carbide rod {stickout:.3g}mm out of its nut, stepped to whole at Ø{soft_d:.2f} ({rule})"


# --- the spindle's nose ------------------------------------------------------------------------------------------

def nose_from_shaft(shaft, force: float, stickout: float = 0.0) -> Band:
    """A spindle's nose from its shaft and bearings (`aicad.kits.cnc.tool_data.SpindleShaft`), read at `force` N (the
    check's load: a ball's contact stiffens with load, so the secant there) acting `stickout` mm past its nut, at a
    cutter's tip (0: at the nut): the motion there over the force, its tilt in it, so the spring carries it with a
    rigid arm to that tip. The stiff end is the stiffest corner of its overhang and span ranges with the span rigid
    (its rotor's core), the soft end the softest corner with the bare shaft bending between its bearings, the centre
    their middles on the bare shaft. The collet is not in it (no source rates one): `tip_ok` names it apart. Rigid
    along the tool and about it."""
    front, rear = BALL_BEARINGS[shaft.front], BALL_BEARINGS[shaft.rear]
    force = max(force, 1e-6)

    def k(a, length, bends):
        kr = force / shaft_nose_deflection(front, rear, shaft.shaft_d, length, a, force, shaft.chuck_d,
                                           shaft.chuck_l, bends, stickout)
        return (math.inf, kr, kr, math.inf, math.inf, math.inf)

    # the span between the bearings carries the rotor's core, pressed on: rigid there at the stiff end, the bare
    # shaft at the soft end (no maker draws the core's grip), the bare shaft's at the centre too
    (alo, ahi), (llo, lhi) = shaft.overhang, shaft.span
    corners = [(a, length) for a in (alo, ahi) for length in (llo, lhi)]  # a longer span bends more but levers
    # its bearings less: neither end is a fixed corner
    stiff = max((k(a, length, False) for a, length in corners), key=lambda t: t[1])
    soft = min((k(a, length, True) for a, length in corners), key=lambda t: t[1])
    mid = k((alo + ahi) / 2, (llo + lhi) / 2, True)[1]
    kc = min(max(mid, soft[1]), stiff[1])
    centre = (math.inf, kc, kc, math.inf, math.inf, math.inf)
    pair = shaft.front if shaft.front == shaft.rear else f"{shaft.front} and {shaft.rear}"
    chuck = f", its last {shaft.chuck_l:g}mm a Ø{shaft.chuck_d:g} chuck" if shaft.chuck_d is not None else ""
    model = (f"its nose from its shaft: Ø{shaft.shaft_d:g}{chuck} on {'2 x ' if shaft.front == shaft.rear else ''}{pair}, "
             f"{llo:g} to {lhi:g}mm apart, {alo:g} to {ahi:g}mm to the nut, the span the bare shaft to "
             f"rigid (its rotor's core); {_n_um(soft[1])} to {_n_um(stiff[1])} at {force:.3g}N"
             f"{f' on a tip {stickout:.3g}mm past the nut' if stickout else ''} (balls by Palmgren's "
             f"contact, no play; the collet apart)")
    sources = tuple(x for x in (shaft.source, front.source, rear.source, BALL_SOURCE) if x is not None)
    return Band(stiff, centre, soft, "typical", model, sources)


def nose(stiffness: float | None) -> Band | None:
    """A spindle's nose, collet included, as a radial spring at its nut (rows: along the tool, then across): its
    stated `stiffness` (N/mm, `Spindle(..., stiffness=)`), rigid along and about (one figure at the nut says nothing
    of its tilt under a cutter's moment: its words say so); None when absent (the term is omitted, with its
    break-even)."""
    if stiffness is None:
        return None
    k = (math.inf, stiffness, stiffness, math.inf, math.inf, math.inf)
    return Band(k, k, k, "given", f"its nose {_n_um(stiffness)} (given, Spindle(..., stiffness=)), at its nut: "
                                "its tilt under the cutter's moment not in it", ())
