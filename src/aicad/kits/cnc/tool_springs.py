"""A tool tip's springs (R2 spec §1 "The tool end"), for `tip_ok`'s tool end (`aicad.kits.cnc.kernel.tip_tool`): an
end mill out of its nut as a stepped carbide rod, and a spindle's nose as a radial spring at its collet nut, its
stated stiffness or read from its shaft and bearings (a `SpindleShaft`, fab gaps 2026-11-08) by the overhung shaft's
mechanics (`shaft_nose_deflection`). Pure."""
import math

from aicad.kits.cnc.tool_data import BALL_BEARINGS
from aicad.cards import Source
from aicad.structure.springs import STEEL_E, Band, n_um_text, middle, weakest


# --- an overhung shaft on ball bearings ---------------------------------------------------------------------------------

def _cantilever(e: float, segments: list) -> float:
    """A stepped cantilever's tip compliance (mm/N) under a tip force: `segments` [(length, I)] from the tip back to
    its root, δ/P = Σ (x₁³ − x₀³)/(3·E·I) over each segment's span x₀..x₁ from the tip."""
    out, x0 = 0.0, 0.0
    for length, i in segments:
        x1 = x0 + length
        out += (x1 ** 3 - x0 ** 3) / (3 * e * i)
        x0 = x1
    return out


# fab gaps 2026-11-08: a ball's contact deflection, inner and outer race together, delta = c * Q^(2/3) / Dw^(1/3) (mm, Q
# the ball's load in N, Dw its diameter in mm): Palmgren's form, its constant the KBC bearing catalogue's (Eq. 10-1,
# Table 10-3: c = 207e-5 at a groove ratio of 0.52, Q in kgf), turned to N (x 9.80665^(-2/3))
BALL_C = 207e-5 * 9.80665 ** (-2 / 3)
BALL_SOURCE = Source("KBC bearing catalogue, 'Bearing Preload' (Eq. 10-1, Table 10-3); NASA RP-1105 (Hamrock and "
                     "Anderson 1983) section 8.2", "a ball's deflection c/sin(a)·(Q²/Da)^(1/3), c 207e-5 at a groove "
                     "ratio of 0.52 (Q in kgf, mm); the most loaded ball's load 5·Fr/Z ('the more conservative "
                     "value of 5')", "typical", url="https://promshop.info/cataloguespdf/kbc10.pdf",
                     note="rigid rings, no clearance: a bearing's play is apart from it; the constant turned to N "
                          "(derived), the radial form for a deep-groove bearing's 0 contact angle")


def ball_bearing_deflection(balls: int, ball_d: float, radial: float) -> float:
    """mm: a deep-groove ball bearing's radial approach under `radial` N (its most loaded ball 5·Fr/Z, `BALL_C`)."""
    if radial <= 0:
        return 0.0
    q = 5.0 * radial / balls
    return BALL_C * q ** (2 / 3) / ball_d ** (1 / 3)


def shaft_nose_deflection(front, rear, shaft_d: float, span: float, overhang: float, force: float,
                          chuck_d: float | None = None, chuck_l: float = 0.0, span_bends: bool = True,
                          stickout: float = 0.0) -> float:
    """mm where `force` N across the tool acts, `stickout` past the nut on a tool rigid in it (0: at the nut), so the
    nose's tilt under the force's moment counts: with a = overhang + stickout, the overhang's bending as a cantilever
    from the front bearing (the chuck's `chuck_l` at the nut on its own Ø, the shaft's rest:
    F·(((s+c)³ - s³)/3EI_c + (a³ - (s+c)³)/3EI_s)), its turn at the front bearing from the span's bending
    (F·a²·L/3EI_s, the bearings simple supports) and each bearing's approach, levered to the force ((a+L)/L at the
    front, a/L at the rear). `span_bends=False`: the span rigid (a rotor's core pressed on the shaft between its
    bearings)."""
    a, length = overhang + stickout, span
    i = math.pi * shaft_d ** 4 / 64
    c = stickout + (chuck_l if chuck_d is not None else 0.0)
    ic = math.pi * chuck_d ** 4 / 64 if chuck_d is not None else i
    bend = force * ((c ** 3 - stickout ** 3) / (3 * STEEL_E * ic) + (a ** 3 - c ** 3) / (3 * STEEL_E * i)
                    + (a * a * length / (3 * STEEL_E * i) if span_bends else 0.0))
    f_front, f_rear = force * (a + length) / length, force * a / length
    return (bend + ball_bearing_deflection(front.balls, front.ball_d, f_front) * (a + length) / length
            + ball_bearing_deflection(rear.balls, rear.ball_d, f_rear) * a / length)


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
             f"rigid (its rotor's core); {n_um_text(soft[1])} to {n_um_text(stiff[1])} at {force:.3g}N"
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
    return Band(k, k, k, "given", f"its nose {n_um_text(stiffness)} (given, Spindle(..., stiffness=)), at its nut: "
                                "its tilt under the cutter's moment not in it", ())
