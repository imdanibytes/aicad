"""What the made parts of a design should read on the bench, before any check of it is tried: each part's weight, and each
diameter it was given a fit on (`Part.fit`). `aicad canary` puts them first on its sheet (`aicad.canary`), since a part
that is not the part that was drawn explains whatever reads wrong after it."""
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

from aicad.core.foretold import Foretold
from aicad.core.graph import Ref
from aicad.core.iso286 import fit_name, general
from aicad.core.part_fields import optional
from aicad.kernel.fab_bom import made_alike
from aicad.kernel.faces import area, faces_of, volume_props
from aicad.kernel.mass import mass_and_centre, nodes
from aicad.kernel.pmi import fit_sizes
from aicad.process import material_of, printer_settings, processes, shop_settings

DENSITY_SPREAD = 0.03  # typical: how far one batch of a material is from its listed density (an alloy's range, a filler)


def made_readings(root, profile) -> list:
    """`[Foretold]` of the evaluated design `root`: the sizes, then the weight, of one of each made part."""
    at = {n.part.path: n for n in nodes(root, tools=False)}
    found = []
    for row, paths in made_alike(root, profile):
        node = at[paths[0]]
        found += [*_sizes(node, paths), *_weight(node, processes()[row.process], paths, profile)]
    return found


def _each(paths) -> str:
    return "" if len(paths) == 1 else f", each of the {len(paths)} alike ({', '.join(paths)}): write the one furthest off"


def _sizes(node, paths) -> list:
    """The diameters given a fit, one reading for a feature however many faces it has."""
    if node.body is None or not node.part.declared_fits:
        return []
    found = {}
    for _, fit, d, upper, lower in fit_sizes(node):
        target = fit.target.node if isinstance(fit.target, Ref) else fit.target
        tool = "a micrometer on it" if fit.shaft else "a bore gauge in it"
        name = f"{node.part.path}: {str(target.path).rsplit('.', 1)[-1]} ⌀{d:g} {fit_name(fit.cls)}"
        found.setdefault(name, Foretold(name, f"{tool}, at 20°C{_each(paths)}", "mm", "parts", d, at_least=d + lower,
                                        at_most=d + upper, parts=tuple(paths)))
    return list(found.values())


def _weight(node, process, paths, profile) -> list:
    """One part's weight, as far off as its surfaces and its material's density may be. A printed part weighs as much less as
    its slicer leaves out of its core: the design reckons it solid."""
    grams, _ = mass_and_centre([node], profile)
    if not grams > 0 or optional(node.part, "weighs") is not None:
        return []
    shape = node.body.shape
    volume, skin = volume_props(shape).Mass(), sum(area(f) for f in faces_of(shape))
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box)
    lo, hi = box.CornerMin(), box.CornerMax()
    size = min(hi.X() - lo.X(), hi.Y() - lo.Y(), hi.Z() - lo.Z())
    tolerance = shop_settings(profile).tolerance
    off = skin * (general(tolerance, size) or 0.0) / 2 / volume + DENSITY_SPREAD
    least, assumes = 1.0, [f"{material_of(node.part, profile).value} within {DENSITY_SPREAD:.0%} of its listed density (typical)",
                           f"every surface within {tolerance}"]
    if process.extruded:
        fdm = printer_settings(profile)
        shell = min(1.0, skin * fdm.walls * fdm.nozzle.value / volume)
        least = shell + fdm.infill * (1 - shell)
        assumes.append(f"printed anywhere from solid, as the design reckons it, to {fdm.walls} walls round {fdm.infill:.0%} "
                       f"infill (project.toml)")
    return [Foretold(f"{node.part.path}: weight", f"weigh it, bare{_each(paths)}", "g", "parts", grams,
                     grams * max(0.0, least - off), grams * (1 + off), parts=tuple(paths), assumes=tuple(assumes))]
