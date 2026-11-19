"""What the router makes (design chains probe, docs/superpowers/specs/2026-10-30-aicad-design-chains-design.md): its
offer as an `aicad.supply.Capability`, read off the recorded router (no geometry, under a second), so an edit to the
router moves it. `capability()` records parts/router.py with `overrides` (`-o y.stroke=200mm` shrinks the bed).

- The envelope: X's and Y's strokes (the cutter's centre covers the stroke, `covers` in the router's checks: 0mm to
  spare); the thickness one face reaches, the least of the cutter's flute (a through cut goes no deeper), Z's reach
  over the spoilboard (its stroke less the 1mm the tip goes into it) and the room under Z's bed (stated: the router's
  docstring's Layout, Z's bed ends at z 152.5, not read from the build); from both faces twice the flute (a second
  setup, marginal).
- The materials: wood (MDF, ply) ok, the router's `tip_ok wood` holding 0.1mm at its 30N; plastics ok (the intake's;
  an easier cut than hardwood, assumed); aluminium marginal, `tip_ok aluminium` straddles its 0.025mm (allowed in the
  router's build with its reason). No steel: nothing checks it.
- The inside radius: 1.25 x the cutter's radius (`cnc_rules.CORNER_TOOL`, Hubs' worked example)."""
import sys

from aicad.kits.machining.cnc_rules import CORNER_TOOL
from aicad.core.units import mm
from aicad.project import recorded
from aicad.supply import MARGINAL, OK, Capability, digest

Z_BED_UNDER = 152.5 * mm   # Z's bed's lower end over the base at mid-travel (the router's docstring's Layout): stated
ROOT = __file__.rsplit("/lib/", 1)[0]


def capability(overrides: dict[str, str] | None = None) -> Capability:
    """The router's offer, from parts/router.py recorded with `overrides`."""
    with recorded("parts/router.py", overrides=overrides, root=ROOT) as r:
        spoil_top = sys.modules[type(r).__module__].SPOIL_TOP
        x, y, z = r.x.stroke, r.y.stroke, r.x.z.stroke
        cutter = r.end_mill
        reach = z - 1 * mm  # the tip 1mm into the spoilboard at Z's low end
        thick = min(cutter.flute_l, reach, Z_BED_UNDER - spoil_top)
        return Capability(
            machine="router", version=digest(ROOT, overrides), process="cnc",
            envelope=(x.to(mm), y.to(mm), round(thick.to(mm), 2)),
            materials={"wood": OK, "plastic": OK,
                       "aluminium": f"{MARGINAL}: tip_ok aluminium straddles its 0.025mm (allowed, with its reason)"},
            inside_radius=round(CORNER_TOOL.value * cutter.d.to(mm) / 2, 2),
            thick_marginal=round(min(2 * cutter.flute_l, reach, Z_BED_UNDER - spoil_top).to(mm), 2),
            evidence=("covers", "tip_ok wood", "tip_ok aluminium"),
            notes=(f"cutter {cutter.name}: {cutter.d.to(mm):.3g}mm, {cutter.flute_l.to(mm):.3g}mm of flute",))
