"""Cutting forces at the tool tip (R1 spec §4): `cutting_force(material, cutter, fz=, ap=, ae=)`, the mean
tangential force a cut puts on the cutter, F̄t = kc·ap·ae·fz·z/(π·D) (Sandvik's net power over the cutting speed:
it does not depend on the spindle's speed), with kc by Kienzle (aluminium: kc1.1·hm^-mc at the mean chip thickness)
or by unit power (wood, MDF, plastics: Shapeoko's K-factors as N/mm²), and its components averaged over a slot
(along the feed (π/4)·0.5·F̄t, across it (π/4)·F̄t, axial 0.3·F̄t). It prints the coefficient's source and spread;
there is no default force: the agent states the force it designs to (`aicad help cutting`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

from aicad.cards._core import Source
from aicad.core.graph import ModelError
from aicad.core.units import Quantity, require, value_text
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
                    note="Rubeo and Schmitz's 6061-T6 dynamometer: 1422 to 620N/mm² at fz 0.05 to 0.25mm, within "
                         "±35% of it")
SHAPEOKO_K = Source("Shapeoko CNC A to Z, feeds and speeds basics", "K-factors in in³/min per hp: about 10 for "
                    "hardwoods and plastics, 30 for softwoods and MDF; 1hp per in³/min is 2.73J/mm³, so kc 273 and "
                    "91N/mm²", "typical",
                    url="https://shapeokoenthusiasts.gitbook.io/shapeoko-cnc-a-to-z/feeds-and-speeds-basics",
                    note="the classical wood coefficients miss experiments by 40% and sometimes over 100% (Porankiewicz "
                         "2011, Mandić 2015)")
PLASTICS_ASSUMED = Source("a plastic's specific cutting force", "PMMA and PC with the hardwoods at 273N/mm², HDPE "
                          "150N/mm²", "typical",
                          note="assumed (R1 research): no sourced coefficient for PMMA, PC or HDPE")
SLOT_AVERAGE = Source("the slot's mean forces", "along the feed (π/4)·(Krc/Ktc)·F̄t, across it (π/4)·F̄t; Krc/Ktc "
                      "0.5 and Kac/Ktc 0.3 (the research's design ratios, from Rubeo and Schmitz's 6061: knc/ktc 0.52 "
                      "to 0.68, kac/ktc 0.20 to 0.39)", "typical",
                      url="https://mtrc.utk.edu/wp-content/uploads/sites/45/2019/09/mechanistic_force_model_comparison.pdf",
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
    "mdf": CutMaterial("mdf", None, None, 2730 / 30, SHAPEOKO_K, 0.4),
    "pmma": CutMaterial("pmma", None, None, 2730 / 10, PLASTICS_ASSUMED, 0.4),
    "polycarbonate": CutMaterial("polycarbonate", None, None, 2730 / 10, PLASTICS_ASSUMED, 0.4),
    "hdpe": CutMaterial("hdpe", None, None, 150.0, PLASTICS_ASSUMED, 0.4),
}


@dataclass(frozen=True)
class Cut:
    """A cut's mean forces (R1): `ft` the mean tangential force, `feed`, `across` and `axial` its slot averages;
    `kc` the coefficient used (N/mm²), `hm` the mean chip thickness (mm, Kienzle's) or None; `cap` the spindle's
    power at the cutter over the cutting speed (F̄t at most that), or None; `text` the working, sources and spread."""

    ft: Quantity
    feed: Quantity
    across: Quantity
    axial: Quantity
    kc: float
    hm: float | None
    cap: Quantity | None
    text: str

    def __str__(self) -> str:
        return self.text


def cutting_force(material, cutter, *, fz, ap, ae, spindle=None, rpm=None, kc=None) -> Cut:
    """The mean force of a cut (R1 spec §4): `material` a name in `CUT_MATERIALS` ("aluminium_6061", "hardwood",
    "mdf", "pmma", ...), `cutter` an `EndMill` (part or spec: its diameter and flutes), `fz` the feed per tooth, `ap`
    the depth and `ae` the width of cut (a slot: ae = D). `spindle` (a `Spindle` part or its spec) and `rpm` (default its top speed) give
    the power cap, F̄t ≤ P/vc (its shaft power at the cutter); `kc` a coefficient of your own (a stress) replaces the
    table's. Returns a `Cut`; no force is assumed: state the one you design to."""
    source = caller_source()
    from aicad.parts.tool_data import EndMillSpec

    spec = getattr(cutter, "spec", cutter)
    if not isinstance(spec, EndMillSpec):
        raise ModelError(f"cutting_force cutter is an EndMill (part or spec, parts.end_mill('C3D_201')), got "
                         f"{value_text(cutter)}", code="bad-check-args", source=source)
    D, z = spec.d.value, spec.flutes
    fz_, ap_, ae_ = (require(v, "length", f"cutting_force {n}", source).value for v, n in ((fz, "fz"), (ap, "ap"),
                                                                                          (ae, "ae")))
    if not (fz_ > 0 and ap_ > 0 and 0 < ae_ <= D + 1e-9):
        raise ModelError(f"cutting_force: fz and ap over 0, ae over 0 and at most the cutter's {spec.d} (a slot: "
                         f"ae={spec.d.value:g}*mm), got fz {fz}, ap {ap}, ae {ae}", code="bad-check-args",
                         source=source)
    mat = CUT_MATERIALS.get(material) if isinstance(material, str) else None
    if mat is None and kc is None:
        raise ModelError(f"cutting_force material {value_text(material)}: aicad has {', '.join(CUT_MATERIALS)}; for "
                         f"another give its coefficient, kc=300*N/mm**2 (unit power: 2730/K, K its in³/min per hp)",
                         code="bad-check-args", source=source)
    phi = math.acos(1 - 2 * ae_ / D)
    hm = 2 * fz_ * ae_ / (D * phi)
    if kc is not None:
        k, how, band = require(kc, "stress", "cutting_force kc", source).value, "your kc", None
    elif mat.kc11 is not None:
        k = mat.kc11 * hm ** -mat.mc
        how, band = (f"Kienzle kc1.1 {mat.kc11:g}N/mm² x hm^-{mat.mc:g} at hm {hm:.3g}mm ({mat.source.title})",
                     mat.band)
    else:
        k, how, band = mat.kc, f"{mat.kc:.0f}N/mm² by unit power ({mat.source.title})", mat.band
    ft = k * ap_ * ae_ * fz_ * z / (math.pi * D)
    feed, across, axial = math.pi / 4 * RADIAL.value * ft, math.pi / 4 * ft, AXIAL.value * ft
    cap = None
    text = (f"F̄t {ft:.3g}N (kc·ap·ae·fz·z/(π·D), {SANDVIK.title}): kc {k:.0f}N/mm², {how}; ap {ap_:g} x ae {ae_:g}mm, "
            f"fz {fz_:g}mm, {z} flutes on Ø{D:g}; slot means: along the feed {feed:.2g}N, across {across:.2g}N, "
            f"axial {axial:.2g}N ({SLOT_AVERAGE.title})")
    if band is not None:
        text += f"; spread ±{band:.0%} ({mat.source.note or mat.source.where})"
    if spindle is not None:
        head = getattr(spindle, "spec", spindle)
        n = (require(rpm, "angular speed", "cutting_force rpm", source).to(RPM) if rpm is not None else
             head.rpm_max.to(RPM))
        vc = math.pi * D / 1000 * n / 60  # m/s
        cap_n = head.power_out.value / vc
        cap = Quantity(cap_n, "force")
        text += (f"; {head.name}'s {head.power_out} at the cutter caps F̄t at {cap_n:.3g}N at {n:.0f}rpm (P/vc)" +
                 (": this cut asks more, the spindle stalls: a lighter cut" if ft > cap_n else ""))
    text += f"; design points 10, 25 to 30 and 50N ({DESIGN_POINTS.title}): state the force you design to"
    return Cut(Quantity(ft, "force"), Quantity(feed, "force"), Quantity(across, "force"), Quantity(axial, "force"),
               k, hm if kc is None and mat.kc11 is not None else None, cap, text)
