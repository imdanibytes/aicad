"""The grown kit: a part's body grown from what it must do, `Grow` (`from aicad.kits.grown import Grow`).

- `grow`: the feature and its brief; `grown_types`: its plain data. The rules a body is laid out under are its process's,
  whichever kit that is from (`aicad.core.grow_types.GrowRules`, `aicad.process.grow_rules_of`).
- In `kernel`: the layout, the forms and the plane stress they are solved in, the solid, and `grown_ok` on the body as
  built.

`aicad help grow` explains it. Pure Python but for `aicad.kits.grown.kernel`: never imports OCP or `aicad.kernel`."""
from aicad.analysis.facets import Reader
from aicad.kit import Kit, register
from aicad.kits.grown.grow import Grow

__all__ = ["Grow"]

# the kit's declaration (`aicad.kit`): found by `aicad/builtin_kits/grown.kit`
KIT = register(Kit(
    name="grown", module=__name__,
    summary="a part's body laid out from the loads it carries, drawn in a form its process can make, and checked",
    stops=(
        # a form that cannot be drawn (`kernel.form`): a keep outside the space, nothing in it, a region in several pieces, an
        # unknown form
        "grow-keep", "grow-empty", "grow-pieces", "grow-form",
        # a force at a port against the load the port states (`kernel.apply`)
        "grow-load-direction",
        # a load or support outside its space, in an avoid or in a stated hole's bore (`kernel.layout`)
        "grow-load-outside", "grow-support-outside"),
    part_checks=("aicad.kits.grown.grow:grown_checks",),
    readers=(Reader("grown_ok", ("strength[part]", "modulus[part]"),
                    "each part's strength and stiffness at its temperature", ("aicad.kits.grown.kernel.check",)),),
))
