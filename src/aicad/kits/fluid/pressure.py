"""Pressure by hand (the hose valve, 2026-10-28): flow through an orifice, and a threaded joint holding a pressure's
end load. Pure Python: never imports OCP or aicad.kernel."""
import math

from aicad.cards._core import Source
from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kits.fluid.seals import SealError
from aicad.kits.mech.spec import check_of

WATER = 1.0e-3  # g/mm³, cold water's density
CD = 0.62  # a sharp-edged orifice's discharge coefficient
ORIFICE = Source("the orifice equation", "Q = Cd A sqrt(2 dp / rho), Cd 0.62 for a sharp edge", "typical")
STRIPPING = Source("Machinery's Handbook, thread stripping", "the external thread's shear area per length about "
                   "pi D1 (P/2 + (d2 - D1) tan(flank)) / P; shear strength 0.58 x yield", "typical",
                   note="from memory")
_FLOW = "L3 M0 T-1 A0"


def orifice_flow(area, dp, *, cd: float = CD) -> Quantity:
    """The water flow (mm³/s) through an orifice of `area` (mm²) across a pressure drop `dp` (a stress)."""
    source = caller_source()
    a = require(area, "area", "orifice_flow area", source).value
    p = require(dp, "stress", "orifice_flow dp", source).value  # MPa = N/mm² = 1e6 g/(mm s²)
    return Quantity(cd * a * math.sqrt(2 * max(p, 0.0) * 1e6 / WATER), _FLOW)


def orifice_drop(flow, area, *, cd: float = CD) -> Quantity:
    """The pressure drop (a stress) for a water `flow` (mm³/s: `15 * fluid.lpm`) through an orifice of `area`."""
    source = caller_source()
    if not isinstance(flow, Quantity) or flow.dim != _FLOW:
        raise SealError(f"orifice_drop flow is a volume a second, 15 * fluid.lpm, got {value_text(flow)}",
                        source=source)
    a = require(area, "area", "orifice_drop area", source).value
    v = flow.value / (cd * a)  # mm/s
    return Quantity(WATER * v * v / 2 / 1e6, "stress")


def thread_holds_ok(spec, engaged, pressure, seal_d, *, yield_strength, safety: float = 2.0, name: str | None = None):
    """A threaded joint holding the end load of `pressure` inside the seal's diameter `seal_d`: the external
    thread's stripping shear over its `engaged` length against 0.58 x `yield_strength` / `safety` (the weaker part's).
    Yields one check."""
    source = caller_source()
    L = require(engaged, "length", "thread_holds engaged", source).value
    p = require(pressure, "stress", "thread_holds pressure", source).value
    d_s = require(seal_d, "length", "thread_holds seal_d", source).value
    fy = require(yield_strength, "stress", "thread_holds yield_strength", source).value
    load = p * math.pi / 4 * d_s ** 2
    P, D1, d2 = spec.pitch.value, spec.minor_d.value, spec.pitch_d.value
    per_length = math.pi * D1 * (P / 2 + (d2 - D1) * math.tan(math.radians(spec.flank_angle.value))) / P
    area = per_length * L
    tau = load / area
    allow = 0.58 * fy / safety
    label = name or f"{spec.label} joint"
    yield check_of(f"{label}: stripping", tau <= allow, measured=f"{tau:.1f}MPa", expected=f"<= {allow:.0f}MPa",
                   fix="a longer engagement or a larger thread",
                   note=f"{load:.0f}N end load ({p * 10:g}bar inside Ø{d_s:g}) over {area:.0f}mm² of thread "
                        f"({L:g}mm engaged; {STRIPPING.title}, typical)")
