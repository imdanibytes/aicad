"""The output section of a kit: what it adds to what leaves aicad, from the records its parts keep
(`aicad.core.noted`). Each entry is a `"module:function"` name (imported on first use, `aicad.kit.function`):

- `drawing_marks=(...)`: `mark(auto, node)`, run on each made part's drawing after the automatic dimensions
  (`drawing.kernel.drawing_auto`): it puts its callouts on the views with `auto.callout`;
- `bored_holes=(...)`: `bored(node, assembly)`, run on each machined part an assembly holds: `(name, call, mouth,
  direction)` of each hole a call of the kit's in the assembly bored in the part, for the part's hole table
  (`hole.kernel.fab_holes.hole_rows`): what it is called there, its `fab.tables.HoleCall`, and in the part's own axes
  the point it opens at and the unit direction it opens in;
- `part_fields=(...)`: `span(node, name, profile)`, run on each part a render colours by a field (`kernel.fields.NAMES`):
  `(PartField, its peak, where that is, a note)`, or None where the part has none of the kit's;
- `step_marks=(...)`: `mark(node)`, run on each part a STEP file holds: a list of what it says of its faces, as
  `aicad.pmi_text`'s `DatumFace`, `ZoneMark` and `SizeMark`;
- `step_lines=(...)`: `lines(marks, face, notes)`, the way back: the lines of a part's `build()` that say those of a STEP
  file's marks the kit has words for, `face(mark)` the source text of the face a mark is on; what it leaves out it says
  in the list `notes` (`kernel.step_source`).

- `diagrams=(("name", "module:function"), ...)`: its own drawings of a whole model, each written by
  `write(result, folder, formats=, width=)`, which returns the row of `aicad drawing`'s reply (`aicad drawing --wiring`).

Only a diagram's name is one to own.

Pure Python: never imports OCP or `aicad.kernel`."""
import re

from aicad.kit import KitError, every_kit, function, kits

error = KitError
FIELDS = ("drawing_marks", "bored_holes", "part_fields", "step_marks", "step_lines")
_FUNCTION = re.compile(r"[A-Za-z_][\w.]*:[A-Za-z_]\w*")


def invalid(kit) -> str | None:
    for name in FIELDS:
        value = getattr(kit, name)
        if not isinstance(value, tuple) or not all(isinstance(f, str) and _FUNCTION.fullmatch(f) for f in value):
            return f"{name} is a tuple of \"module:function\" names, got {value!r}"
    if not isinstance(kit.diagrams, tuple) or not all(
            isinstance(d, tuple) and len(d) == 2 and isinstance(d[0], str) and d[0] and isinstance(d[1], str)
            and _FUNCTION.fullmatch(d[1]) for d in kit.diagrams):
        return f"diagrams is a tuple of (name, \"module:function\") pairs, got {kit.diagrams!r}"
    return None


def owned(kit) -> dict:
    return {"diagram": {name for name, _ in kit.diagrams}}


def core_clash(kit) -> str | None:
    return None


def wants(kit) -> tuple:
    """Nothing of another kit's."""
    return ()


def refs(kit, every: dict) -> str | None:
    return None


def merged(ranked: list) -> None:
    pass


def each(name: str) -> list:
    """Every kit's functions of the field `name` (`FIELDS`), in the kits' load order: the loaded kits', as a part that
    keeps a kit's records names the kit; of `step_lines` every installed kit's, as a STEP file names none."""
    return [function(f) for kit in (every_kit() if name == "step_lines" else kits()) for f in getattr(kit, name)]


def diagram(name: str):
    """The function that writes the diagram `name`, an installed kit's."""
    return function({n: f for kit in every_kit() for n, f in kit.diagrams}[name])
