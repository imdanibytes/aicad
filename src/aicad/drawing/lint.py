"""The `undimensioned-feature` lint (M9 spec §10, M9b Task 10; per hole and per direction): each
manufacturing feature of a made part located and sized on its drawing, by its automatic dimensions (`Sheet.auto`), its
declared ones (`Sheet.dims`) or a callout that covers it. Info, a check of completeness, not of correctness; never a
build lint, since only a drawing knows. Pure.

- **Coverage keys:** each record carries `covers`, the plain-string keys of what it shows (`kernel.drawing_auto`:
  `located A1 x`, the hole `A1` along shop x; `sized A1`, its size; `located p.pk[0] y`, `sized p.pk[0] z`, a
  pocket instance along y, its depth along z; `corner p.pk[0] x lo`, one end of its floor's extent; `located
  p.round`, `sized p.round`, a fillet's callout). Only records `placed` `drawn` or `table` count (a hole located by,
  or a callout printed in, a hole table); one `not placed` counts for nothing.
- **The features** (`LintFeature`, `kernel.drawing_auto.features`): each `Holes` and clip mount (each of its holes:
  located along the two shop axes square to its axis, and sized), each cutting `Extrude` instance (located along
  its two plan axes, sized along them and along its depth, a through cut has none), each fillet and chamfer, and
  each cutting `Revolve` (its profile's diameters and shoulders) and external `Thread`, an assembly's `Cut` of the
  part (read from the region it removes, as a pocket), each cutting `Sweep` (its path and its section), `Draft` and
  `Split`, and each cut with no automatic dimensions (a `Loft` or `HelicalSweep`, a `Shell`: `auto` False). A need is a tuple of alternatives, each a tuple of keys, met when
  every key of one is covered: a pocket's plan size is `sized i x` (a declared dimension between two of its faces)
  or both its `corner` ordinates.
- **The finding:** `<feature path>: neither located nor sized on its drawing`, or `: not located`, `: not sized`, at
  the part's path and the feature's line, in feature order. A feature with no automatic dimensions that nothing
  covers is `<path>: not checked (<kind>): ...`, so a clean lint never claims coverage it did not check.
- **`undimensioned-body`** (an info; `undimensioned_body`): a body joined from several solids
  (`solids`: a floor and its ribs, a slab and its boss; a pattern's instances each count) has walls and steps, which
  the automatic step dimensions give (`kernel.drawing_auto._steps`: each solid's faces by ordinates, a cylinder's
  diameter and axis, a sweep's path and section). One finding per part with a solid neither a declared `Dim` names nor its placed automatic
  records cover (`kernel.drawing_auto.body_needs`): `the body joins <n> solids (<names>): the walls and steps of
  <those> are not dimensioned ...`, at the part's line.
- **On the sheet** (`gaps`): all of these, and the notes of what the drawing could not dimension, are written on the
  sheet too (`sheet.noted`).
- **`drawing-tolerance`** (spec §11, a warning; `out_of_tolerance`): a declared dimension whose measured value lies
  outside the limits it is drawn with (`tolerance.bounds`: a modelled press fit drawn H7): `<expr> measures <v>,
  outside <low> to <high> (<its text>)`, at the `Dim`'s line. The dimension is drawn as declared, never moved to
  fit."""
import re
from dataclasses import dataclass

from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.core import iso286 as tolerance
from aicad.drawing.model import Unsized

CODE = "undimensioned-feature"
BODY_CODE = "undimensioned-body"
TOLERANCE_CODE = "drawing-tolerance"
COUNTED = ("drawn", "table")
TODO = "; declare"  # where a finding turns from what is missing to what the modeller can do


@dataclass(frozen=True)
class LintFeature:
    """One manufacturing feature the lint asks of: its `path`, its holes' table ids (empty for none), its `source`
    line, its `located` and `sized` needs (each a tuple of alternatives, each a tuple of keys), and `auto` False with
    `kind` for a cut the drawing dimensions no part of by itself."""

    path: str
    holes: tuple = ()
    source: str | None = None
    located: tuple = ()
    sized: tuple = ()
    auto: bool = True
    kind: str = ""
    items: tuple = ()  # the paths its keys name (its instances, or itself), which `not checked` looks for


def covered(records) -> set:
    """The keys the placed records of `records` cover."""
    return {k for r in records if r.get("placed") in COUNTED for k in r.get("covers", ())}


def _met(needs, keys: set) -> bool:
    return all(any(set(alt) <= keys for alt in need) for need in needs)


def undimensioned(part: str, features, auto, dims) -> list[Diagnostic]:
    """The findings for the made part at `part` (the module docstring): `features` its `LintFeature`s, `auto` and `dims`
    the sheet's records with their `placed` and `covers`."""
    keys = covered(list(auto) + list(dims))
    out = []
    for f in features:
        if not f.auto and not any(k.split(" ")[1] in f.items for k in keys if " " in k):
            out.append(Diagnostic(INFO, CODE, part, f"{f.path}: not checked ({f.kind}): the drawing dimensions no "
                                  f"{f.kind} by itself{TODO} its Dims in drawing() to locate and size it",
                                  source=f.source))
            continue
        located, sized = _met(f.located, keys), _met(f.sized, keys)
        if located and sized:
            continue
        what = "neither located nor sized on its drawing" if not (located or sized) else \
            "not located" if not located else "not sized"
        out.append(Diagnostic(INFO, CODE, part, f"{f.path}: {what}", source=f.source))
    return out


def gaps(findings, notes, dims) -> list[str]:
    """What the sheet leaves undimensioned (#319), a line each, for the sheet itself: the notes that say so (`Unsized`, each
    with its view), a declared dimension with no room, and the `findings` of the features none of those names, less
    what each finding tells the modeller to do."""
    told = [f"{n.removeprefix('not placed: ')}{f' (view {n.view})' if n.view else ''}" for n in notes if isinstance(n, Unsized)]
    told += [f"{r['expr']} (view {r['view']})" for r in dims if r["placed"] == "not placed"]
    for d in findings:
        what = d.message.split(TODO)[0]
        named = re.compile(re.escape(what.split(": ")[0]) + r"(?![\w.])")
        if not any(named.search(t) for t in told):
            told.append(what)
    return told


def undimensioned_body(part: str, solids, dims, source=None, auto=(), needs=None) -> list[Diagnostic]:
    """The `undimensioned-body` info of the made part at `part` (the module docstring): `solids` its body's solid
    features as `(path, instances)`, `dims` the sheet's declared records (their `located`, `sized`, `placed`),
    `auto` its automatic ones and `needs` (`{path: needs}`, `kernel.drawing_auto.body_needs`) what each solid's
    automatic step dimensions must cover; a solid a `Dim` names, or whose needs the placed records meet, is
    dimensioned."""
    n = sum(k for _, k in solids)
    if n < 2:
        return []
    named = {f for r in dims if r.get("placed", "drawn") != "not placed" for f in (*r.get("located", ()),
                                                                                  *r.get("sized", ()))}
    keys = covered(list(auto) + list(dims))
    needs = needs or {}
    left = [p for p, _ in solids if p not in named and not (p in needs and _met(needs[p], keys))]
    if not left:
        return []

    def name(p, k):
        short = p.rsplit(".", 1)[-1]
        return f"{short} x{k}" if k > 1 else short
    return [Diagnostic(INFO, BODY_CODE, part,
                       f"the body joins {n} solids ({', '.join(name(p, k) for p, k in solids)}): the walls and steps "
                       f"of {', '.join(p.rsplit('.', 1)[-1] for p in left)} are not dimensioned (their automatic "
                       f"ordinates were not all placed){TODO} them as Dims in drawing()",
                       source=source)]


def out_of_tolerance(part: str, dims) -> list[Diagnostic]:
    """The `drawing-tolerance` warnings of the made part at `part` (the module docstring), from its declared
    dimensions' records (`kernel.drawing_dims`: `value`, `limits`, `text`, `source`), in declaration order."""
    out = []
    for r in dims:
        if r.get("limits") is None or not tolerance.outside(r["value"], *r["limits"]):
            continue
        low, high = r["limits"]
        n = tolerance.num
        out.append(Diagnostic(WARNING, TOLERANCE_CODE, part,
                              f"{r['expr']} measures {n(r['value'], 4)}, outside {n(low, 4)} to {n(high, 4)} "
                              f"({r['text']}): the model is not what the drawing allows",
                              measured=n(r["value"], 4), expected=f"{n(low, 4)} to {n(high, 4)}",
                              source=r.get("source")))
    return out
