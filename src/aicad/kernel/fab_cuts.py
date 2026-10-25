"""The fab pack's cut list (F1 spec §4, plan Task 7): what is bought by length and how each end is machined, read from
the build's specs and features; and the cables' cut list as W1 wrote it (`kernel.cable_export`), with the BOM ids and a
row for each crimp contact the catalogue names.

- rails: the first hole's distance from each end (E), from the rail's own `Holes` positions (`hole_axes`), against the
  maker's `end_min` to `end_max` (`fab-rail-end` outside them);
- ball screws: each end's journal by THK's shape (`BallScrewSpec.ends()`) and the `EndSupport` that touches it;
- extrusions: each end's taps from `Extrusion.ends`, and any other `Holes` feature as an access hole;
- drag chains: their links; belts: their length to buy (`fab_bom.belt_length`); any other part with a `length`: its
  length. The stock length a part is cut from is in no
  spec yet: each row says "gap: see GAPS.md" and has a `Gap` of its own.

`ids` maps a BOM designation ("MGN12 rail 500mm") to its C id (`fab_bom.bom_rows`' stock rows). A value the catalogue
does not give (a crimp contact's part number, a spec's maker bounds) is a `Gap`, never a typed-in number."""
from collections import Counter

from aicad.core.units import Quantity
from aicad.diagnostics import WARNING, Diagnostic
from aicad.fab.gaps import Gap
from aicad.fab.tables import CutRow
from aicad.kernel.fab_bom import _designation, _leaves, _words, belt_length

ROUND = 3  # mm: end distances and lengths to a thousandth


def _g(v: float) -> str:
    return f"{round(v, ROUND) + 0.0:g}"


def _first_holes(part, *skip):
    """The part's `Holes` feature called `holes` (a rail's), else the first one not named in `skip`."""
    from aicad.core.features import Holes

    found = [f for f in part.features if isinstance(f, Holes) and f.name not in skip]
    return next((f for f in found if f.name == "holes"), found[0] if found else None)


def _bounds(spec) -> tuple:
    """`(lo, hi, who)` the maker's end distances in mm and whose they are ("HIWIN"), None where the spec gives none."""
    lo, hi = getattr(spec, "end_min", None), getattr(spec, "end_max", None)
    if not (isinstance(lo, Quantity) and isinstance(hi, Quantity)):
        return None, None, ""
    src = getattr(lo, "source", None)
    return lo.value, hi.value, (src.title.split()[0] if src is not None and src.title else "given")


def _centred(spec, length: float) -> float:
    """The rail length nearest `length` whose centred holes (`RailSpec.holes`) put the first hole mid-way between the
    maker's bounds."""
    lo, hi, _ = _bounds(spec)
    mid, pitch = (lo + hi) / 2, spec.pitch.value
    n0 = int((length - 2 * mid) // pitch) + 1
    best = None
    for n in range(max(n0 - 1, 1), n0 + 2):
        cand = (n - 1) * pitch + 2 * mid
        xs = [x.value for x in spec.holes(Quantity(cand, "length"))]
        if lo - 1e-6 <= xs[0] <= hi + 1e-6 and (best is None or abs(cand - length) < abs(best - length)):
            best = cand
    return round(best if best is not None else (n0 - 1) * pitch + 2 * mid, ROUND)


def _rail(node, desig, count, gaps, diags):
    """`(end_a, end_b)` of a rail and its findings."""
    from aicad.kernel.hole_checks import hole_axes

    spec, length = node.part.spec, node.part.length.value
    holes = _first_holes(node.part)
    xs = sorted(a.point[0] for a in hole_axes(node, holes))
    e = (xs[0], length - xs[-1])
    lo, hi, who = _bounds(spec)
    if lo is None:
        gaps.append(Gap(node.part.path, f"{spec.name} rail: the maker's first-hole distances are not "
                                                    f"in its spec",
                        "give the RailSpec end_min= and end_max= from its catalogue (with a Source)"))
        return tuple(f"E {_g(v)}mm (maker's bounds unpublished)" for v in e)
    text = tuple(f"E {_g(v)}mm ({who} {lo:g} to {hi:g})" for v in e)
    if any(not lo - 1e-6 <= v <= hi + 1e-6 for v in e):
        fixed = _centred(spec, length)
        outside = [f"{'ab'[i]} {_g(v)}mm" for i, v in enumerate(e) if not lo - 1e-6 <= v <= hi + 1e-6]
        diags.append(Diagnostic(
            WARNING, "fab-rail-end", node.part.path,
            f"{node.part.path}: the {spec.name} rail's first hole is {' and '.join(outside)} from the end, outside "
            f"{who}'s {lo:g} to {hi:g}mm: cut it to a rail length of {_g(fixed)}mm (its centred holes then sit within "
            f"them), or allow('fab-rail-end', reason=...) if the cut is right", source=node.part._source))
    return text


_SHAPE = {"BK": "J", "FK": "H"}  # THK's journal shapes of the fixed units (FixedEnd's docstring)


def _journal(end, journal=None) -> str:
    """One end's machining as THK's drawing gives it."""
    from aicad.parts.screw_data import FixedEnd

    if end is None:
        return "plain thread to the tip"
    if isinstance(end, FixedEnd):
        e = journal if journal is not None else end.e
        shape = _SHAPE.get(end.unit[:2], "")
        return (f"{end.unit}: {shape + ', ' if shape else ''}Ø{_g(end.bearing.value)} h7 x {_g(e.value)}, "
                f"{end.thread} x {_g(end.thread_l.value)}, Ø{_g(end.motor.value)} h7 x {_g(end.f.value)}")
    return (f"{end.unit}: K, Ø{_g(end.d.value)} h7 x {_g(end.e.value)}, snap-ring groove Ø{_g(end.groove_d.value)} x "
            f"{_g(end.groove_w.value)} at {_g(end.groove_at.value)}")


def _supports(parent, node, cache) -> list:
    """The `EndSupport` specs' names that touch `node`'s part in `parent`, from the connection graph."""
    from aicad.kernel.connections import Graph
    from aicad.parts.ballscrews import EndSupport

    if parent is None:
        return []
    if id(parent) not in cache:
        cache[id(parent)] = Graph(parent)
    g = cache[id(parent)]
    name = next((n for n, c in parent.children.items() if c is node), None)
    return [parent.children[n].part.spec.name for n in (g.neighbours(name) if name else ())
            if isinstance(parent.children[n].part, EndSupport)]


def _screw(node, parent, cache):
    """`(end_a, end_b)` of a ball screw: its floating end at z = 0, its fixed end at the motor."""
    spec = node.part.spec
    fixed, floating = spec.ends()
    touching = _supports(parent, node, cache)

    def end(e, journal=None):
        text = _journal(e, journal)
        if e is None:
            return text
        mate = [t for t in touching if t == e.unit]
        return text + (f"; mates {mate[0]}" if mate else f"; no {e.unit} touches it in the model")

    return end(floating), end(fixed, spec.journal)


def _extrusion(node, gaps):
    from aicad.parts.frame_data import TAP_DEPTH

    spec, taps = node.part.spec, len(node.part.spec.taps())
    tap = f"{spec.tap.name} tap x {taps}, {_g(TAP_DEPTH.value)}mm deep"
    return tuple(tap if e == "tap" else "none" for e in node.part.ends)


def _access(node, desig, ids, count) -> list:
    """A row for each of an extrusion's `Holes` other than its end taps: its access holes, at their mouths in the
    extrusion's own axes."""
    from aicad.core.features import Holes
    from aicad.kernel.hole_checks import hole_axes

    rows = []
    for holes in node.part.features:
        if not isinstance(holes, Holes) or holes.name in ("end_a", "end_b"):
            continue
        at = "; ".join(f"({_g(a.point[0])}, {_g(a.point[1])}, {_g(a.point[2])})" for a in hole_axes(node, holes))
        rows.append(CutRow(ids.get(desig, ""), "extrusions", f"{desig}: {holes.name}", "", "", "", "",
                           f"access holes Ø{_g(2 * holes.r)}mm at {at}" + (f"; {count}" if count else "")))
    return rows


def _contacts(result, records) -> tuple[list, list]:
    """`(rows, gaps)`: a row for each crimp contact the cables' terminals name (`Terminal.contact`, with its source),
    and a gap for each terminal that takes one and gives none. A ferrule (one on each conductor) is its own crimp."""
    from aicad.parts.cable_data import Terminal
    from aicad.parts.cables import model_cables

    used: Counter = Counter()
    seen: dict = {}
    for cable in model_cables(result.built.part):
        got = records.get(cable.path)
        if got is None:
            continue
        for i in range(2):
            term = cable.terminal_at(i)  # W3 (Decision 10): at a Socket port, what the end is crimped with
            if isinstance(term, Terminal) and not term.per_core:
                used[term.name] += int(got.get(f"terminal {'ab'[i]} count").value) if got.get(
                    f"terminal {'ab'[i]} count") is not None else 1
                seen[term.name] = term
    rows, gaps = [], []
    for name, term in seen.items():
        pins = term.pins
        if term.contact is not None:
            rows.append(CutRow("", "cables", term.contact, "", "", "", "",
                               f"crimp contact for {name}, x {used[name]} housings"
                               + (f" of {pins} pins" if pins else "") + f" ({term.contact_source.title})"))
        else:
            gaps.append(Gap(name, f"{name}: its crimp contact's part number is not in aicad's catalogue "
                                  f"({used[name]} housing{'s' if used[name] != 1 else ''} used)",
                            "Terminal(..., contact=\"<part number>\", contact_source=Source(...)) from the "
                            "housing's maker, or read it from its catalogue page"))
    return rows, gaps


def cut_rows(result, ids, profile) -> tuple[list[CutRow], list[Diagnostic], list[Gap]]:
    """`(rows, findings, gaps)` for the build `result`: the bought-by-length rows grouped by BOM designation, the
    extrusions' access holes, and the cables' crimp contacts. `ids` maps a BOM designation to its C id."""
    from aicad.kernel.cables import is_wiring
    from aicad.kernel.cable_export import _records
    from aicad.parts.ballscrews import BallScrew
    from aicad.parts.frame import DragChain, Extrusion
    from aicad.kits.mech.belt import Belt
    from aicad.parts.linear import Rail
    from aicad.process import machined, process_of

    root = result.built
    groups: dict = {}
    for node, parent in _leaves(root):
        part = node.part
        if process_of(part, profile).value != "none" or machined(part, profile) or is_wiring(part):
            continue
        length = getattr(part, "length", None)
        belt = belt_length(node, parent)
        if belt is not None:
            desig = f"{_designation(part)} {_words(type(part).__name__)} {belt:g}mm{' loop' if part.closed else ''}"
            groups.setdefault(desig, []).append((node, parent, belt))
            continue
        if not isinstance(length, Quantity):
            continue
        desig = f"{_designation(part)} {_words(type(part).__name__)} {length.value:g}mm"
        groups.setdefault(desig, []).append((node, parent, length.value))
    rows, diags, gaps, access, cache = [], [], [], [], {}
    for desig, members in groups.items():
        node, parent, length = members[0]
        part = node.part
        count = f"x {len(members)}" if len(members) > 1 else ""
        a = b = ""
        stock = None
        shown = _g(length)
        if isinstance(part, Belt):  # F1 Task 11: an open belt clamped at both ends, a closed one a loop
            a = b = "" if part.closed else "clamped: its engagement in the length"
            if part.closed:
                stock = "a closed loop of its pitch length"
        elif isinstance(part, Rail):
            a, b = _rail(node, desig, count, gaps, diags)
        elif isinstance(part, BallScrew):
            a, b = _screw(node, parent, cache)
        elif isinstance(part, Extrusion):
            a, b = _extrusion(node, gaps)
            access += _access(node, desig, ids, count)
        elif isinstance(part, DragChain):
            shown = f"{part.links} links ({_g(length)}mm)"
            stock = "links of its spec"
        if stock is None:  # no spec gives the stock length a part is cut from: a gap, never a silent blank
            stock = "gap: see GAPS.md"
            gaps.append(Gap(node.part.path, f"{desig}: the stock length it is cut from is not in its spec",
                            "order it from a stated stock length and say so with buy(...)'s why=, or give the spec "
                            "a stock length from its catalogue"))
        rows.append(CutRow(ids.get(desig, ""), "bought", desig, shown, a, b, stock, count))
    try:
        records = _records(result)[0]
    except (AttributeError, KeyError, TypeError):
        records = {}
    contacts, cgaps = _contacts(result, records)
    return [*rows, *access, *contacts], diags, [*gaps, *cgaps]


def cables_tsv(result, ids) -> str:
    """W1's cables cut list (`cable_export.cut_list`) as it writes it, its cable rows given the BOM id of their stock
    row (`ids`, by designation); "" where the build has no cables or ran no checks."""
    from aicad.kernel.cable_export import _clips, _records, _warnings, cut_list

    try:
        records, chains = _records(result)
    except (AttributeError, KeyError, TypeError):
        return ""
    if not records:
        return ""
    text = cut_list(result.built.part.path, records, chains, _warnings(result), _clips(result))
    out, table = [], False
    for line in text.split("\n"):
        cells = line.split("\t")
        if cells[0] == "cable" and len(cells) > 1 and cells[1] == "spec":
            out.append("id\t" + line)
            table = True
        elif table and line and not line.startswith("#") and cells[0] in records:
            got = records[cells[0]]
            spec = got["spec"].value
            given = got["given"].value
            desig = (f"{spec} cable {getattr(given, 'value', given):g}mm" if given != "" else f"{spec} cable")
            out.append(ids.get(desig, "") + "\t" + line)
        else:
            table = table and bool(line)
            out.append(line)
    return "\n".join(out)
