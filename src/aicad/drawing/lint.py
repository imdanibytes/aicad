"""The `undimensioned-feature` lint (M9 spec §10, M9b Task 10): each manufacturing feature of a made part located and
sized on its drawing, by its automatic dimensions (`Sheet.auto`), its declared ones (`Sheet.dims`) or a callout that
covers it. Info, a check of completeness, not of correctness; never a build lint, since only a drawing knows. Pure.

- **The features** (`kernel.drawing_auto.features`): each `Holes` instance and each clip mount the hole table lists
  (`<clip> mount`), with its holes' table ids; each cutting `Extrude` or `Box`; each chamfer and fillet.
- **Counted:** a record whose `placed` is `drawn` or `table` (a hole located by, or a callout printed in, a hole
  table); one `not placed` counts for nothing.
- **Located:** a declared record that locates the feature (`located`: a `Dim.distance` or `Dim.angle` naming it or
  one of its holes), else its automatic records do: there is one, every one of them is placed, and each of its holes
  has its ordinates on both edges of its view (`bottom` and `left`, or the table's two columns).
- **Sized:** a declared record that sizes it (`sized`: a `Dim.diameter` of it), else its automatic records do: there
  is one, every one is placed, and each of its holes is in a placed callout.
- **The finding:** `<feature path>: neither located nor sized on its drawing`, or `: not located`, `: not sized`,
  at the part's path and the feature's line, in feature order."""
from aicad.diagnostics import INFO, Diagnostic

CODE = "undimensioned-feature"
COUNTED = ("drawn", "table")


def _covered(path: str, holes: tuple, auto, dims, half: str) -> bool:
    if any(path in r.get(half, ()) for r in dims if r.get("placed") in COUNTED):
        return True
    mine = [r for r in auto if path in r.get(half, ())]
    if not mine or any(r.get("placed") not in COUNTED for r in mine):
        return False
    for h in holes:
        if half == "located":
            edges = {r["edge"] for r in mine if r["kind"] == "ordinate" and any(x.get("hole") == h for x in r["holes"])}
            if len(edges) < 2:
                return False
        elif not any(r["kind"] == "callout" and h in r["holes"] for r in mine):
            return False
    return True


def undimensioned(part: str, features, auto, dims) -> list[Diagnostic]:
    """The findings for the made part at `part` (the module docstring): `features` its `(path, holes, source)` (holes
    the table ids, empty for a feature that is no hole; source its line), `auto` and `dims` the sheet's records with
    their `placed`."""
    out = []
    for path, holes, source in features:
        located = _covered(path, tuple(holes), auto, dims, "located")
        sized = _covered(path, tuple(holes), auto, dims, "sized")
        if located and sized:
            continue
        what = "neither located nor sized on its drawing" if not (located or sized) else \
            "not located" if not located else "not sized"
        out.append(Diagnostic(INFO, CODE, part, f"{path}: {what}", source=source))
    return out
