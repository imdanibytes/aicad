"""A grown print's rules (grown bodies spec §5a): the fdm process's `Process.grow`, from `[fdm]` and the part's printed
material (`aicad.structure.data.Printed`).

Pure Python: never imports OCP or `aicad.kernel`."""
import math

from aicad.core.grow_types import GrowRules
from aicad.process import mechanical_of, print_direction_of, strengths_of


def grow_rules(part, profile, plane):
    """A grown FDM part's `GrowRules`. Members and openings no narrower than two extrusion lines (2 x `[fdm] nozzle`, and
    `[fdm] min_wall`); sharp corners (an organic form costs a print nothing); no taper; closed openings free. Where the
    print direction (`print_direction_of`) lies in the plane, members stand within `[fdm] max_overhang` of it (each
    whole degree that close: a member further over prints as an unsupported overhang), and a member along it is loaded
    across its layers: the allowables are the in-plane strength and modulus along the layers and the across-layer ones
    (`Printed.s_z`, `e x e_ratio`) along the print direction, Hankinson's between (`GrowRules.at`). Where it is the
    plane's normal every member lies in a layer: the in-plane figures alone. A print direction oblique to the plane is
    read as lying in it (its projection: the across-layer figures along it, the safe side), its directions free.
    A member is read solid, as it is drawn: print it so (a slicer's sparse infill thins it)."""
    s = profile.settings("fdm")
    least = max(2 * float(s.nozzle.value), float(s.min_wall.value))
    tension, compression, modulus = strengths_of(part, profile)
    _, data = mechanical_of(part, profile)
    pd = print_direction_of(part, profile).value
    angle = plane.angle(pd)
    directions = None
    if angle is not None and float(s.max_overhang.value) < 90.0:
        reach = int(math.floor(float(s.max_overhang.value) + 1e-9))
        directions = tuple(sorted({round((angle + k) % 180.0, 6) for k in range(-reach, reach + 1)}))
    along = across = None
    if not plane.along_normal(pd) and hasattr(data, "s_z"):
        if angle is None:  # oblique: its projection onto the plane
            n = plane.n
            dot = sum(a * b for a, b in zip(pd, n))
            angle = plane.angle(tuple(a - dot * b for a, b in zip(pd, n)))
        if angle is not None:
            along = (angle + 90.0) % 180.0
            across = (float(data.s_z.value), compression, modulus * float(data.e_ratio.value))
    return GrowRules(min_member=least, min_gap=least, inside_r=0.0, outside_r=0.0, taper_deg=0.0,
                     directions=directions, hollows="free", tension=tension, compression=compression,
                     modulus=modulus, along=along, across=across)


def grow_text() -> str:
    """`aicad help grow_fdm` (MCP aicad://reference/grow_fdm): what the fdm process does to a grown body."""
    return "\n".join([
        "A grown print (process = \"fdm\"): the rules Grow lays out and draws with (aicad help grow)",
        "",
        "  least member and gap   two extrusion lines (2 x [fdm] nozzle) and [fdm] min_wall, the larger",
        "  corners                sharp: an organic form costs a print nothing, so form=\"smooth\" suits it",
        "  taper                  none",
        "  hollows                free",
        "  directions             where the print direction lies in the plane, members stand within",
        "                         [fdm] max_overhang (45deg) of it; a member further over would print unsupported",
        "  allowables             in-plane along the layers; along the print direction the across-layer strength",
        "                         and modulus (the printed material's s_z and e_ratio), Hankinson's between. A print",
        "                         direction along the plane's normal puts every member in a layer",
        "  section                flat",
        "",
        "A member is read solid, as drawn: print it so (a slicer's sparse infill thins it).",
    ])
