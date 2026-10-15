"""Cutting forces at the tool tip (R1 spec §4): `cutting_force(material, cutter, fz=, ap=, ae=)`, the mean
tangential force a cut puts on the cutter, F̄t = kc·ap·ae·fz·z/(π·D) (Sandvik's net power over the cutting speed:
it does not depend on the spindle's speed), with kc by Kienzle (aluminium: kc1.1·hm^-mc at the mean chip thickness)
or by unit power (wood, MDF, plastics: Shapeoko's K-factors as N/mm²), and its components averaged over a slot
(along the feed (π/4)·0.5·F̄t, across it (π/4)·F̄t, axial 0.3·F̄t), and its peak: the largest instant tangential
force, Σ kc·ap·h over the flutes engaged, h = fz·sinφ (derived from the same mechanistic model: one flute in a slot
peaks at π x its mean, three at about its mean). It prints the coefficient's source and spread;
there is no default force: the agent states the force it designs to (`aicad help cutting`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, force_text, require, value_text
from aicad.core.units import rpm as RPM
from aicad.errors import caller_source
from aicad.parts.drive_data import Factor

SANDVIK = Source("Sandvik Coromant, milling formulas", "net power Pc = ae·ap·vf·kc/(60·10⁶) kW, vf = fz·n·z: so "
                 "F̄t = Pc/vc = kc·ap·ae·fz·z/(π·D); hm = 2·fz·ae/(D·φe), φe = arccos(1 - 2·ae/D)", "maker",
                 url="https://cdn.sandvik.coromant.com/files/sitecollectiondocuments/services/metal-cutting-e-learning/"
                     "formulas-and-definitions/formulas-and-deinitions-for-milling-metric-enu.pdf")
KIENZLE_AL = Source("Kienzle's specific cutting force for aluminium", "kc1.1 350N/mm², mc 0.25 (Wikipedia, citing "
                    "Abellán-Nebot et al. 2025)", "public",
                    url="https://en.wikipedia.org/wiki/Cutting_force_%28machining%29",
                    note="Rubeo and Schmitz's 6061-T6 dynamometer: 1422 to 620N/mm² at fz 0.05 to 0.25mm (hm 0.016 "
                         "to 0.078mm), within ±35% of it")
KIENZLE_HM = (0.016, 0.078)  # mm: the mean chip thicknesses Rubeo and Schmitz measured (KIENZLE_AL's note)
SHAPEOKO_K = Source("Shapeoko CNC A to Z, feeds and speeds basics", "K-factors in in³/min per hp: about 10 for "
                    "hardwoods and plastics, 30 for softwoods and MDF; 1hp per in³/min is 2.73J/mm³, so kc 273 and "
                    "91N/mm²", "typical",
                    url="https://shapeokoenthusiasts.gitbook.io/shapeoko-cnc-a-to-z/feeds-and-speeds-basics",
                    note="the classical wood coefficients miss experiments by 40% and sometimes over 100% "
                         "(Porankiewicz 2011, Mandić 2015)")
SHAPEOKO_MDF = Source(SHAPEOKO_K.title, SHAPEOKO_K.where, "typical", url=SHAPEOKO_K.url,
                      note=SHAPEOKO_K.note + "; for MDF the one orthogonal-cutting study (Teng et al. 2014) implies "
                           "800 to 1600N/mm², ten times this, but at a tenth of a router's cutting speed and with "
                           "ambiguous force labels (the R1 research keeps 91)")
PEAK = Source("the mechanistic milling model (Rubeo and Schmitz 2016, the R1 research's)", "a tooth's tangential "
              "force kc·ap·h, h = fz·sinφ over its engagement; the mean F̄t is its average over the turn",
              "typical", url="https://mtrc.utk.edu/wp-content/uploads/sites/45/2019/09/"
                             "mechanistic_force_model_comparison.pdf",
              note="derived: the largest instant sum over the flutes engaged (Kienzle's kc at each instant's h for a "
                   "metal); a cutter's own mode is far above tooth passing, so the cutter deflects with the peak, "
                   "while a frame whose modes sit under tooth passing (hobby gantries 22 to 67Hz, teeth 200Hz to "
                   "1.5kHz: the R1 research) sees roughly the mean")
PLASTICS_ASSUMED = Source("a plastic's specific cutting force", "PMMA and PC with the hardwoods at 273N/mm², HDPE "
                          "150N/mm²", "typical",
                          note="assumed: no sourced coefficient for PMMA, PC or HDPE (R1 research)")
SLOT_AVERAGE = Source("the slot's mean forces", "along the feed (π/4)·(Krc/Ktc)·F̄t, across it (π/4)·F̄t; Krc/Ktc "
                      "0.5 and Kac/Ktc 0.3 (the research's design ratios, from Rubeo and Schmitz's 6061: knc/ktc "
                      "0.52 to 0.68, kac/ktc 0.20 to 0.39)", "typical",
                      url="https://mtrc.utk.edu/wp-content/uploads/sites/45/2019/09/"
                          "mechanistic_force_model_comparison.pdf",
                      note="derived: in wood the radial force turns negative for a sharp tool (Porankiewicz 2011)")
RADIAL, AXIAL = Factor(0.5, SLOT_AVERAGE), Factor(0.3, SLOT_AVERAGE)
DESIGN_POINTS = Source("design points for a hobby router's cutting force", "10N finishing, 25 to 30N wood roughing "
                       "with 1/4in tools, 50N aggressive", "typical",
                       url="https://sienci.com/wp-content/uploads/2022/09/Stiffness-Rating-with-Commentary.pdf",
                       note="the R1 research's: Sienci measured 10 to 15N along the feed slotting maple")


@dataclass(frozen=True)
class CutMaterial:
    """A material's specific cutting force: Kienzle's `kc11` and `mc` (a metal), or a flat `kc` (unit power), with
    its `source` and its spread `band` (± a fraction)."""

    name: str
    kc11: float | None
    mc: float | None
    kc: float | None
    source: Source
    band: float


CUT_MATERIALS = {
    "aluminium_6061": CutMaterial("aluminium_6061", 350.0, 0.25, None, KIENZLE_AL, 0.35),
    "hardwood": CutMaterial("hardwood", None, None, 2730 / 10, SHAPEOKO_K, 0.4),
    "plywood": CutMaterial("plywood", None, None, 2730 / 10, SHAPEOKO_K, 0.4),
    "oak": CutMaterial("oak", None, None, 2730 / 10, SHAPEOKO_K, 0.4),
    "softwood": CutMaterial("softwood", None, None, 2730 / 30, SHAPEOKO_K, 0.4),
    "pine": CutMaterial("pine", None, None, 2730 / 30, SHAPEOKO_K, 0.4),
    "mdf": CutMaterial("mdf", None, None, 2730 / 30, SHAPEOKO_MDF, 0.4),
    "pmma": CutMaterial("pmma", None, None, 2730 / 10, PLASTICS_ASSUMED, 0.4),
    "polycarbonate": CutMaterial("polycarbonate", None, None, 2730 / 10, PLASTICS_ASSUMED, 0.4),
    "hdpe": CutMaterial("hdpe", None, None, 150.0, PLASTICS_ASSUMED, 0.4),
}


@dataclass(frozen=True)
class Cut:
    """A cut's mean forces (R1): `ft` the mean tangential force, `feed`, `across` and `axial` its slot averages (by
    the slot's ratios when ae < D: then their split is not exact, `ft` is); `kc` the coefficient used (N/mm²), `hm`
    the mean chip thickness (mm, Kienzle's) or None; `cap` the spindle's power at the cutter over the cutting speed
    (F̄t at most that), or None; `text` the working, sources and spread; `peak` the largest instant tangential force
    (`PEAK`: one flute in a slot π x `ft`)."""

    ft: Quantity
    feed: Quantity
    across: Quantity
    axial: Quantity
    kc: float
    hm: float | None
    cap: Quantity | None
    text: str
    peak: Quantity | None = None

    def __str__(self) -> str:
        return self.text


def _peak(z: int, phi_e: float, tooth) -> float:
    """The largest instant sum of `tooth(φ)` over `z` flutes evenly spaced, each cutting over 0 ≤ φ ≤ `phi_e` (up
    milling; down milling's φ over its own span reads alike): sampled over one tooth's pitch, with the instants a
    flute leaves the cut."""
    pitch = 2 * math.pi / z
    steps = 3600
    thetas = [pitch * i / steps for i in range(steps + 1)] + [(phi_e - pitch * j) % pitch for j in range(z)]
    best = 0.0
    for t in thetas:
        total = 0.0
        for j in range(z):
            phi = (t + pitch * j) % (2 * math.pi)
            if phi <= phi_e + 1e-12:
                total += tooth(min(phi, phi_e))
        best = max(best, total)
    return best


def cutting_force(material, cutter, *, fz, ap, ae, spindle=None, rpm=None, kc=None) -> Cut:
    """The mean force of a cut (R1 spec §4): `material` a name in `CUT_MATERIALS` ("aluminium_6061", "hardwood",
    "mdf", "pmma", ...), `cutter` an `EndMill` (part or spec: its diameter, flutes and flute length), `fz` the feed
    per tooth, `ap` the depth (at most its flutes) and `ae` the width of cut (a slot: ae = D). `spindle` (a `Spindle`
    part or its spec) and `rpm` (in its speed range; default its top speed) give the power cap, F̄t ≤ P/vc (its
    shaft power at the cutter at its top speed, its torque held below it: P·n/n_max, derived); `kc` a coefficient of your own (a stress over 0) replaces the table's. Returns a
    `Cut`; no force is assumed: state the one you design to."""
    source = caller_source()
    from aicad.parts.tool_data import END_MILLS, EndMillSpec, ToolSpec

    spec = getattr(cutter, "spec", cutter)
    if not isinstance(spec, EndMillSpec):
        raise ModelError(f"cutting_force cutter is an EndMill (part or spec, parts.end_mill('C3D_201')), got "
                         f"{value_text(cutter)}", code="bad-check-args", source=source)
    fault = spec.fault()  # batch 10 (fuzz B16): a spec of your own, checked before it is read
    if fault is not None:
        raise ModelError(f"cutting_force cutter: {fault}", code="bad-check-args", source=source)
    D, z = spec.d.value, spec.flutes
    fz_, ap_, ae_ = (require(v, "length", f"cutting_force {n}", source).value for v, n in ((fz, "fz"), (ap, "ap"),
                                                                                          (ae, "ae")))
    if not (math.isfinite(fz_) and fz_ > 0 and ap_ > 0 and 0 < ae_ <= D + 1e-9):  # batch 10 (B15): fz finite
        raise ModelError(f"cutting_force: fz and ap over 0 and finite, ae over 0 and at most the cutter's {spec.d} "
                         f"(a slot: ae={spec.d.value:g}*mm), got fz {fz}, ap {ap}, ae {ae}", code="bad-check-args",
                         source=source)
    ae_ = min(ae_, D)  # a width a hair over D (float noise on a slot) is the slot: acos takes nothing past -1
    flute = spec.flute_l.value
    if ap_ > flute + 1e-9:
        longer = [n for n, e in END_MILLS.items() if abs(e.d.value - D) < 1e-6 and e.flute_l.value >= ap_ - 1e-9]
        raise ModelError(f"cutting_force ap {ap}: deeper than the {spec.name}'s {spec.flute_l} of flutes: "
                         + (f"a cutter with longer flutes ({', '.join(longer)}), or " if longer else "")
                         + f"passes of at most {spec.flute_l} (ap={flute:g}*mm)", code="bad-check-args",
                         source=source)
    if spindle is None and rpm is not None:
        raise ModelError("cutting_force rpm= is the spindle's speed for its power cap: give the spindle too "
                         "(spindle=parts.spindle('DC52_500W')), or leave rpm off", code="bad-check-args",
                         source=source)
    head = None if spindle is None else getattr(spindle, "spec", spindle)
    if head is not None and not isinstance(head, ToolSpec):
        raise ModelError(f"cutting_force spindle is a Spindle (part or spec, parts.spindle('DC52_500W')), got "
                         f"{value_text(spindle)}", code="bad-check-args", source=source)
    if head is not None and rpm is not None:
        n = require(rpm, "angular speed", "cutting_force rpm", source).to(RPM)
        lo, hi = head.rpm_min.to(RPM), head.rpm_max.to(RPM)
        if not lo - 1e-6 <= n <= hi + 1e-6:
            raise ModelError(f"cutting_force rpm {rpm}: the {head.name} runs {head.rpm_min} to {head.rpm_max}: give "
                             f"rpm= in that range (rpm={hi:g}*rpm), or leave rpm= off for its top speed",
                             code="bad-check-args", source=source)
    mat = CUT_MATERIALS.get(material) if isinstance(material, str) else None
    if mat is None and kc is None:
        raise ModelError(f"cutting_force material {value_text(material)}: aicad has {', '.join(CUT_MATERIALS)}; for "
                         f"another give its coefficient, kc=300*N/mm**2 (unit power: 2730/K, K its in³/min per hp)",
                         code="bad-check-args", source=source)
    phi = math.acos(max(-1.0, 1 - 2 * ae_ / D))
    if not phi > 0:  # batch 4: a width under about 1e-16 x D reads no engagement at all
        raise ModelError(f"cutting_force ae {ae}: too narrow for the {spec.d} cutter to engage (its engagement angle "
                         f"reads 0): give the width the cutter takes, a slot ae={D:g}*mm or a part of it",
                         code="bad-check-args", source=source)
    hm = 2 * fz_ * ae_ / (D * phi)
    if kc is not None:
        k, how, band = require(kc, "stress", "cutting_force kc", source).value, "your kc", None
        if not (math.isfinite(k) and k > 0):  # batch 10 (fuzz B15): an infinite kc gave an infinite force
            raise ModelError(f"cutting_force kc is a specific cutting force over 0 and finite (kc=300*N/mm**2), "
                             f"got {kc}", code="bad-check-args", source=source)
    elif mat.kc11 is not None:
        k = mat.kc11 * hm ** -mat.mc
        how, band = (f"Kienzle kc1.1 {mat.kc11:g}N/mm² x hm^-{mat.mc:g} at hm {hm:.3g}mm ({mat.source.title})",
                     mat.band)
    else:
        k, how, band = mat.kc, f"{mat.kc:.0f}N/mm² by unit power ({mat.source.title})", mat.band
    ft = k * ap_ * ae_ * fz_ * z / (math.pi * D)
    if kc is None and mat.kc11 is not None:  # Kienzle at each instant's chip: kc1.1·h^(1-mc)·ap
        peak = _peak(z, phi, lambda p: mat.kc11 * max(fz_ * math.sin(p), 0.0) ** (1 - mat.mc) * ap_)
    else:
        peak = _peak(z, phi, lambda p: k * ap_ * fz_ * math.sin(p))
    feed, across, axial = math.pi / 4 * RADIAL.value * ft, math.pi / 4 * ft, AXIAL.value * ft
    f = lambda x: force_text(Quantity(x, "force"))  # noqa: E731
    slot = ae_ >= D - 1e-9
    split = ("slot means" if slot else f"by the slot's ratios (published for a slot: at ae {ae_:g}mm, under D "
                                       f"{D:g}mm, the split is not exact; F̄t is)")
    text = (f"F̄t {f(ft)} (kc·ap·ae·fz·z/(π·D), {SANDVIK.title}): kc {k:.0f}N/mm², {how}; ap {ap_:g} x ae {ae_:g}mm, "
            f"fz {fz_:g}mm, {z} flute{'' if z == 1 else 's'} on Ø{D:g}; {split}: along the feed {f(feed)}, across "
            f"{f(across)}, axial {f(axial)} ({SLOT_AVERAGE.title}); peak {f(peak)}, {peak / ft:.2g} x F̄t (the "
            f"largest instant Σ kc·ap·fz·sinφ over the flutes cutting, derived: the cutter deflects with it, a frame "
            f"whose modes sit under tooth passing with roughly the mean)")
    if band is not None:
        text += f"; spread ±{band:.0%} ({mat.source.note or mat.source.where})"
        if mat.kc11 is not None and not KIENZLE_HM[0] <= hm <= KIENZLE_HM[1]:
            text += (f", outside the measured hm {KIENZLE_HM[0]:g} to {KIENZLE_HM[1]:g}mm (this cut's {hm:.3g}mm): "
                     f"the spread is larger")
    cap = None
    if head is not None:
        n = rpm.to(RPM) if rpm is not None else head.rpm_max.to(RPM)
        vc = math.pi * D / 1000 * n / 60  # m/s
        top = head.rpm_max.to(RPM)
        # audit m12: constant torque below its top speed (a VFD spindle's below its base speed: the R1 research)
        power = head.power_out.value * min(1.0, n / top)
        cap_n = power / vc
        cap = Quantity(cap_n, "force")
        at = (f" at {top:.0f}rpm, {Quantity(power, 'power')} at {n:.0f}rpm (derived: constant torque below its top "
              f"speed)" if n < top - 1e-6 else "")
        text += (f"; {head.name}'s {head.power_out} at the cutter{at} caps F̄t at {f(cap_n)} at {n:.0f}rpm (P/vc)" +
                 (": this cut asks more, the spindle stalls: a lighter cut" if ft > cap_n else ""))
    text += f"; design points 10, 25 to 30 and 50N ({DESIGN_POINTS.title}): state the force you design to"
    return Cut(Quantity(ft, "force"), Quantity(feed, "force"), Quantity(across, "force"), Quantity(axial, "force"),
               k, hm if kc is None and mat.kc11 is not None else None, cap, text, Quantity(peak, "force"))
