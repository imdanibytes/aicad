"""The `undimensioned-feature` lint (M9 spec §10, M9b Task 10; per hole and per direction since fix batch 6): each
manufacturing feature of a made part located and sized on its drawing, by its automatic dimensions (`Sheet.auto`), its
declared ones (`Sheet.dims`) or a callout that covers it. Info, a check of completeness, not of correctness; never a
build lint, since only a drawing knows. Pure.

- **Coverage keys:** each record carries `covers`, the plain-string keys of what it shows (`kernel.drawing_auto`:
  `located A1 x`, the hole `A1` along shop x; `sized A1`, its size; `located p.pk[0] y`, `sized p.pk[0] z`, a
  pocket instance along y, its depth along z; `corner p.pk[0] x lo`, one end of its floor's extent; `located
  p.round`, `sized p.round`, a fillet's callout). Only records `placed` `drawn` or `table` count (a hole located by,
  or a callout printed in, a hole table); one `not placed` counts for nothing.
- **The features** (`Feature`, `kernel.drawing_auto.features`): each `Holes` and clip mount (each of its holes:
  located along the two shop axes square to its axis, and sized), each cutting `Extrude` instance (located along
  its two plan axes, sized along them and along its depth, a through cut has none), each fillet and chamfer, and
  each cut with no automatic dimensions (a cutting `Revolve`, `Loft` or `HelicalSweep`, a `Shell`, `Split`, `Draft`,
  an assembly's `Cut` of the part: `auto` False). A need is a tuple of alternatives, each a tuple of keys, met when
  every key of one is covered: a pocket's plan size is `sized i x` (a declared dimension between two of its faces)
  or both its `corner` ordinates.
- **The finding:** `<feature path>: neither located nor sized on its drawing`, or `: not located`, `: not sized`, at
  the part's path and the feature's line, in feature order. A feature with no automatic dimensions that nothing
  covers is `<path>: not checked (<kind>): ...`, so a clean lint never claims coverage it did not check.
- **`drawing-tolerance`** (spec §11, a warning; `out_of_tolerance`): a declared dimension whose measured value lies
  outside the limits it is drawn with (`tolerance.bounds`: a modelled press fit drawn H7): `<expr> measures <v>,
  outside <low> to <high> (<its text>)`, at the `Dim`'s line. The dimension is drawn as declared, never moved to
  fit."""
from dataclasses import dataclass

from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.drawing import tolerance

CODE = "undimensioned-feature"
TOLERANCE_CODE = "drawing-tolerance"
COUNTED = ("drawn", "table")


@dataclass(frozen=True)
class Feature:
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
    """The findings for the made part at `part` (the module docstring): `features` its `Feature`s, `auto` and `dims`
    the sheet's records with their `placed` and `covers`."""
    keys = covered(list(auto) + list(dims))
    out = []
    for f in features:
        if not f.auto and not any(k.split(" ")[1] in f.items for k in keys if " " in k):
            out.append(Diagnostic(INFO, CODE, part, f"{f.path}: not checked ({f.kind}): the drawing dimensions no "
                                  f"{f.kind} by itself; declare its Dims in drawing() to locate and size it",
                                  source=f.source))
            continue
        located, sized = _met(f.located, keys), _met(f.sized, keys)
        if located and sized:
            continue
        what = "neither located nor sized on its drawing" if not (located or sized) else \
            "not located" if not located else "not sized"
        out.append(Diagnostic(INFO, CODE, part, f"{f.path}: {what}", source=f.source))
    return out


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
