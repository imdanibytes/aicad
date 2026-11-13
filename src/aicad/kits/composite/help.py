"""`aicad help composite` (the COPV, 2026-10-28): the composite kit's page, the text the CLI prints and the MCP
resource `aicad://reference/composite` serves. Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad composite: filament-wound pressure vessels (from aicad.kits import composite)",
    "",
    "Domes: a meridian (r, z) from the equator (z 0) to the polar opening, where the helical fibres turn",
    "  DOME = composite.Dome.isotensoid(73.25 * mm, 16 * mm)   the netting dome: helical fibres alone carry the "
    "pressure at one stress all over it (geodesic, r sin a = r0)",
    "  composite.Dome.ellipse(radius, depth, polar), Dome.hemisphere(radius, polar), Dome.through([(r, z), ...])   "
    "any other end; its imbalance and bridging are checked",
    "  DOME.depth, .points (dense), .gamma, .curvature, .volume, .outline(n)",
    "",
    "Plies and the liner",
    "  composite.T700_EPOXY, composite.EGLASS_EPOXY   unidirectional plies (composite.Lamina: e1, e2, g12, nu12, "
    "xt, density, material, realised 0.8: a wound vessel's share of the coupon strength)",
    "  composite.Plies(composite.T700_EPOXY, 3, 0.6 * mm)   three layers of 0.6mm (a helical layer is its +a and -a "
    "pass together)",
    "  composite.Liner(composite.AL6061_T6, 2.7 * mm, polar_wall=, neck=25 * mm, boss=12 * mm)   a load-sharing "
    "metal liner: its wall on the cylinder, rising to polar_wall (twice it) at the openings; composite.TI6AL4V a "
    "spacecraft COPV's titanium liner (typical)",
    "",
    "The vessel: on its axis +z, the cylinder from z 0 to its length, the fore dome and neck above, the aft dome and "
    "boss below; every section (r, z) for Revolve(...on(Datum.axial(\"+z\")))",
    "  VESSEL = composite.Vessel(DOME, 378 * mm, liner=..., helical=Plies(...), hoop=Plies(...), cover=Plies(...), "
    "band=10 * mm, drop=2 * mm)",
    "  VESSEL.liner_section(), .cavity_section() (cut it), .helical_section(), .hoop_section(), .cover_section()",
    "  VESSEL.capacity() (mm³), .angle(r) (the helical angle from the axis), .helical_t(r) (thicker toward the "
    "opening, held one band width out), .top, .roof, .hoop_r(), .cover_r()",
    "  self.hw = composite.wound(self.helical, onto=self.liner)   in an Assembly's build(): wound on it for good; a "
    "build order takes them off as one (up to 4 parts)",
    "  the wound parts: process = \"wound\" (filament winding about the part's turn_axis, +z); its lint wound-cut "
    "flags a face that is not a surface of revolution about it (a hole or flat severs fibres)",
    "",
    "Strength (aicad.kits.composite.analysis; every rule typical unless it says so)",
    "  yield from VESSEL.checks(working=300 * composite.bar, test=450 * composite.bar, autofrettage=520 * "
    "composite.bar, burst=None, cycles=10000)",
    "    burst: the cylinder's layers (liner elastic-perfectly plastic, plies linear) stepped through the "
    "autofrettage, then on until a ply's fibres reach their wound strength; against twice the test pressure",
    "    side-wall failure: the hoop plies nearer their strength than the helical ones at the design burst",
    "    fibre stress ratio: at the design burst over at 2/3 of the test pressure (ISO 11119-2 7.1.3: carbon 2.4, "
    "aramid 3.1, glass 3.6)",
    "    autofrettage, liner at zero (compression <= 0.95 yield, no reverse yield), liner at working pressure "
    "(<= 0.6 yield), liner at test pressure (no more yield)",
    "    liner fatigue: cycles from zero to the test pressure on the liner's S-N curve (Smith-Watson-Topper), smooth "
    "metal",
    "    dome shape: the helical plies' hoop load against the dome's own (0 on an isotensoid, within 5%); no "
    "bridging: the fibres' normal curvature on the liner >= 0",
    "  composite.netting(VESSEL, p), composite.VesselCylinder(VESSEL).path([p, ...]) (States: liner stresses, fibre "
    "stresses), .burst([autofrettage]), composite.bridging(VESSEL)   pressures in MPa",
    "  not in aicad yet: the liner's dome and neck stresses, ply drop-off bending, polymer liners and boss blow-out "
    "(Type 4), stress rupture, impact and damage, temperature, the winding pattern's tows and its machine",
)


def composite_text() -> str:
    """The text of `aicad help composite` and of `aicad://reference/composite` (no trailing newline)."""
    return "\n".join(_LINES)
