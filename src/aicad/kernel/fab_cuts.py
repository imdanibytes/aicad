"""The fab pack's cut list (F1 spec §4, plan Task 7): what is bought by length and how each end is machined, read from
the build's specs and features; and the cables' cut list as W1 wrote it (`kernel.cable_export`), with the BOM ids and a
row for each crimp contact the catalogue names.

- rails: the first hole's distance from each end (E), from the rail's own `Holes` positions (`hole_axes`), against the
  maker's `end_min` to `end_max` (`fab-rail-end` outside them);
- ball screws: each end's journal by THK's shape (`BallScrewSpec.ends()`) and the `EndSupport` that touches it;
- extrusions: each end's taps from `Extrusion.ends`, and any other `Holes` feature as an access hole;
- drag chains: their links; belts: their length to buy (`fab_bom.belt_length`); spacer sleeves: cut from the tube
  their spec names (`SleeveSpec.stock`); hardware sold by its size (`sold_by_size`: a bolt, a pin) is no row; any
  other part with a `length`: its length. A rail's and a ball screw's order comes from its spec's `cut` (`mech.stock_data.CutStock`, spec §6: the
  length, the maker's cut tolerance, a ball screw's machined ends, the piece it is cut from; past the maker's longest
  piece, `fab-stock-length`); any other part's stock length is in no spec yet: its row says "gap: see GAPS.md" and has
  a `FabGap` of its own.

`row_of` maps a part's path to its BOM row (`fab_bom.Bom.row_of`). A value the catalogue
does not give (a crimp contact's part number, a spec's maker bounds) is a `FabGap`, never a typed-in number."""
from collections import Counter
from dataclasses import replace

from aicad.core.units import Quantity
from aicad.diagnostics import WARNING, Diagnostic
from aicad.fab.gaps import FabGap
from aicad.fab.tables import CutRow
from aicad.kernel.fab_bom import _designation, _leaves, _words, belt_length
from aicad.traits import capable, has
from aicad.core.part_fields import optional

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


def _rail(node, gaps, diags):
    """`(end_a, end_b)` of a rail and its findings."""
    from aicad.hole.kernel.hole_checks import hole_axes

    spec, length = node.part.spec, node.part.length.value
    holes = _first_holes(node.part)
    xs = sorted(a.point[0] for a in hole_axes(node, holes))
    e = (xs[0], length - xs[-1])
    lo, hi, who = _bounds(spec)
    if lo is None:
        gaps.append(FabGap(node.part.path, f"{spec.name} rail: the maker's first-hole distances are not "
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


def _fixed(end) -> bool:
    """Whether a ball screw's machined end is a fixed unit's (BK, FK: its journal steps to a thread and a motor
    journal), not a floating one's (BF, FF: a plain journal with a snap-ring groove)."""
    return hasattr(end, "thread_l")


def _journal(end, journal=None) -> str:
    """One end's machining as THK's drawing gives it."""
    if end is None:
        return "plain thread to the tip"
    if _fixed(end):
        e = journal if journal is not None else end.e
        shape = _SHAPE.get(end.unit[:2], "")
        return (f"{end.unit}: {shape + ', ' if shape else ''}Ø{_g(end.bearing.value)} h7 x {_g(e.value)}, "
                f"{end.thread} x {_g(end.thread_l.value)}, Ø{_g(end.motor.value)} h7 x {_g(end.f.value)}")
    return (f"{end.unit}: K, Ø{_g(end.d.value)} h7 x {_g(end.e.value)}, snap-ring groove Ø{_g(end.groove_d.value)} x "
            f"{_g(end.groove_w.value)} at {_g(end.groove_at.value)}")


def _supports(parent, node, cache) -> list:
    """The `EndSupport` specs' names that touch `node`'s part in `parent`, from the connection graph."""
    from aicad.kernel.connections import Graph

    if parent is None:
        return []
    if id(parent) not in cache:
        cache[id(parent)] = Graph(parent)
    g = cache[id(parent)]
    name = next((n for n, c in parent.children.items() if c is node), None)
    return [parent.children[n].part.spec.name for n in (g.neighbours(name) if name else ())
            if capable(parent.children[n].part, "thrust-support")]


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


def _extrusion(node):
    spec, taps = node.part.spec, len(node.part.spec.taps())
    tap = f"{spec.tap.name} tap x {taps}, {_g(spec.tap_depth.value)}mm deep"
    return tuple(tap if e == "tap" else "none" for e in node.part.ends)


def _access(node, desig) -> tuple:
    """A row (no id or count yet) for each of an extrusion's `Holes` other than its end taps: its access holes, at
    their mouths in the extrusion's own axes."""
    from aicad.core.features import Holes
    from aicad.hole.kernel.hole_checks import hole_axes

    rows = []
    for holes in node.part.features:
        if not isinstance(holes, Holes) or holes.name in ("end_a", "end_b"):
            continue
        at = "; ".join(f"({_g(a.point[0])}, {_g(a.point[1])}, {_g(a.point[2])})" for a in hole_axes(node, holes))
        rows.append(CutRow("", "extrusions", f"{desig}: {holes.name}", "", "", "", "",
                           f"access holes Ø{_g(2 * holes.r)}mm at {at}"))
    return tuple(rows)


def _machined(spec) -> str:
    """A ball screw's ends as its order names them: each end's support unit and THK's shape ("BF10 (THK shape K) at
    end a, BK10 (J) at end b"), a plain end "a plain thread"."""
    fixed, floating = spec.ends()

    def one(e):
        if e is None:
            return "a plain thread"
        shape = _SHAPE.get(e.unit[:2], "") if _fixed(e) else "K"
        return f"{e.unit} (THK shape {shape})" if shape else e.unit

    return f"{one(floating)} at end a, {one(fixed)} at end b"


def _order(node, desig, length, diags):
    """A rail's or ball screw's cut-to-length order from its spec's `cut` (`stock_data.CutStock`): the length, the
    maker's cut tolerance, a ball screw's machined ends and the piece it is cut from; a length past the maker's
    longest piece is a `fab-stock-length` finding. None where the spec has no `cut` (a gap)."""
    spec = node.part.spec
    cut = getattr(spec, "cut", None)
    if cut is None:
        return None
    ball = capable(node.part, "screw-track")
    name = spec.name if ball else f"{spec.name} rail"
    if not cut.fits(length):
        src = getattr(cut.longest, "source", None)
        diags.append(Diagnostic(
            WARNING, "fab-stock-length", node.part.path,
            f"{node.part.path}: {desig} (+{_g(cut.plus.value)}mm) is longer than {cut.maker}'s longest {name}, "
            f"{_g(cut.longest.value)}mm ({src if src is not None else 'given with its CutStock'}): "
            + ("a larger screw, a coarser grade from a maker that rolls it longer, or a shorter travel"
               if ball else "two rails joined end to end (the maker's matched joint, E 0 to -0.3mm), or a shorter "
                            "travel")
            + ", or allow('fab-stock-length', reason=...) naming the maker that sells it", source=node.part._source))
    return cut.order(name, length, _machined(spec) if ball else "")


def _contacts(result, records) -> tuple[list, list, list]:
    """`(rows, gaps, findings)`: a row for each crimp contact the cables' terminals take (`Terminal.contact_for`, by
    the cable's core section, with its source), a gap for each terminal that takes one and gives none, and a
    `fab-contact-wire` finding for a cable whose cores no contact of its terminal takes. A ferrule (one on each
    conductor) is its own crimp. Where a cable's core section is unpublished and its terminal has more than one
    contact, the row names each by its wire range."""
    from aicad.cables.catalogue import Terminal
    from aicad.cables.cable import model_cables

    used: Counter = Counter()
    seen: dict = {}
    housings: Counter = Counter()
    diags, warned = [], set()
    for cable in model_cables(result.built.part):
        got = records.get(cable.path)
        if got is None:
            continue
        spec = cable.spec
        section = getattr(getattr(spec, "mm2", None), "value", None)
        for i in range(2):
            term = cable.terminal_at(i)  # W3 (Decision 10): at a Socket port, what the end is crimped with
            if not isinstance(term, Terminal) or term.per_core:
                continue
            n = got.get(f"terminal {'ab'[i]} count")
            n = int(n.value) if n is not None else 1
            housings[term.name] += n
            seen[term.name] = term
            if not term.crimp_contacts():
                continue
            chosen, choices = term.contact_for(section)
            if chosen is None and section is not None:
                if (cable.path, term.name) not in warned:
                    warned.add((cable.path, term.name))
                    diags.append(Diagnostic(
                        WARNING, "fab-contact-wire", cable.path,
                        f"{cable.path}: its {section:.3g}mm² cores ({spec.name}) fit no {term.name} crimp contact: "
                        + "; ".join(f"{c.part} takes {c.range_text}" for c in choices)
                        + f" ({choices[0].source.title}): a cable whose cores one of them takes, or another housing",
                        source=cable.source))
                continue
            used[(term.name, chosen.part if chosen is not None else None)] += n
    rows, gaps = [], []
    for (name, part), count in used.items():
        term = seen[name]
        pins = term.pins
        tail = f", x {count} housings" + (f" of {pins} pins" if pins else "")
        if part is not None:
            c = next(c for c in term.crimp_contacts() if c.part == part)
            rows.append(CutRow("", "cables", c.part, "", "", "", "",
                               f"crimp contact for {name} ({c.range_text}){tail} ({c.source.title})"))
        else:
            choices = term.crimp_contacts()
            rows.append(CutRow("", "cables", " or ".join(c.part for c in choices), "", "", "", "",
                               f"crimp contact for {name}, by its wire (the cable's core section is unpublished): "
                               + "; ".join(f"{c.part} {c.range_text}" for c in choices)
                               + f"{tail} ({choices[0].source.title})"))
    for name, term in seen.items():
        if not term.crimp_contacts() and term.form != "plug":  # fab gaps 2026-11-07: a soldered plug crimps nothing
            n = housings[name]
            gaps.append(FabGap(name, f"{name}: its crimp contact's part number is not in aicad's catalogue "
                                  f"({n} housing{'s' if n != 1 else ''} used)",
                            "Terminal(..., contacts=(CrimpContact(\"<part number>\", wire=(low, high), "
                            "source=Source(...)),)) from the housing's maker, or read it from its catalogue page"))
    return rows, gaps, diags


def _id(row_of, path: str) -> str:
    row = row_of.get(path)
    return "" if row is None else row.id


def _cut_of(node, parent, desig, length, cache, diags, gaps) -> CutRow:
    """One part's cut row (no id or count yet): how its ends are machined and what it is cut from."""
    part = node.part
    a = b = ""
    stock = None
    shown = _g(length)
    if has(part, "belt"):  # an open belt clamped at both ends, a closed one a loop
        a = b = "" if part.closed else "clamped: its engagement in the length"
        if part.closed:
            stock = "a closed loop of its pitch length"
    elif capable(part, "rail-track"):
        a, b = _rail(node, gaps, diags)
    elif capable(part, "screw-track"):
        a, b = _screw(node, parent, cache)
    elif capable(part, "t-slot"):
        a, b = _extrusion(node)
    elif has(part, "cable-carrier"):
        shown = f"{part.links} links ({_g(length)}mm)"
        stock = "links of its spec"
    elif optional(part, "hardware_kind") == "sleeve":
        a = b = "square, deburred"
        stock = part.spec.stock
    if capable(part, "rail-track") or capable(part, "screw-track"):
        stock = _order(node, desig, length, diags)
    elif stock is None and isinstance(optional(part, "stock_length"), Quantity):
        # fab gaps 2026-11-07: a part of its own kind states the bar it is cut from (a DIN rail's 2m)
        bar = part.stock_length
        src = optional(part, "stock_source")
        stock = f"cut from a {_g(bar.value)}mm bar" + (f" ({src})" if src is not None else "")
        a = b = a or "square, deburred"
    if stock is None:  # no spec gives the stock length a part is cut from: a gap, never a silent blank
        stock = "gap: see GAPS.md"
        gaps.append(FabGap(part.path, f"{desig}: the stock length it is cut from is not in its spec",
                           "order it from a stated stock length and say so with buy(...)'s why=, or give the spec "
                           "a stock length from its catalogue"))
    return CutRow("", "bought", desig, shown, a, b, stock, "")


def cut_rows(result, row_of, profile) -> tuple[list[CutRow], list[Diagnostic], list[FabGap]]:
    """`(rows, findings, gaps)` for the build `result`: the bought-by-length parts, those of one BOM row cut and
    machined alike one row (every part read: two extrusions of one length with other access holes are two rows), the
    extrusions' access holes, and the cables' crimp contacts. `row_of` maps a part's path to its BOM row
    (`fab_bom.Bom.row_of`)."""
    from aicad.cables.kernel.solve import is_wiring
    from aicad.cables.kernel.harness import _records
    from aicad.process import machined, process_of

    groups: dict = {}  # (BOM id, designation, how it is cut, its access holes) -> [how many, its findings, its gaps]
    cache: dict = {}
    for node, parent in _leaves(result.built):
        part = node.part
        if process_of(part, profile).value != "none" or machined(part, profile) or is_wiring(part):
            continue
        length = belt_length(node, parent)
        if length is not None:
            desig = f"{_designation(part)} {_words(type(part).__name__)} {length:g}mm{' loop' if part.closed else ''}"
        elif not isinstance(optional(part, "length"), Quantity):
            continue
        else:
            length = part.length.value
            desig = f"{_designation(part)} {_words(type(part).__name__)} {length:g}mm"
            if optional(part, "sold_by_size"):  # a bolt's or a pin's length is in its designation: bought as is
                if optional(part, "hardware_kind") != "sleeve":  # a sleeve is cut from tube (its designation says so)
                    continue
                desig = _designation(part)
        diags, gaps = [], []
        cut = replace(_cut_of(node, parent, desig, length, cache, diags, gaps), id=_id(row_of, part.path))
        holes = _access(node, desig) if capable(part, "t-slot") else ()
        groups.setdefault((desig, cut, holes), [0, diags, gaps])[0] += 1
    order = list(dict.fromkeys(desig for desig, _, _ in groups))  # one designation's rows together
    ranked = sorted(groups.items(), key=lambda g: order.index(g[0][0]))
    rows, access, diags, gaps = [], [], [], []
    for (_, cut, holes), (n, found, missing) in ranked:
        count = f"x {n}" if n > 1 else ""
        rows.append(replace(cut, note=count))
        access += [replace(h, id=cut.id, note=h.note + (f"; {count}" if count else "")) for h in holes]
        diags += found
        gaps += missing
    try:
        records = _records(result)[0]
    except (AttributeError, KeyError, TypeError):
        records = {}
    contacts, cgaps, cdiags = _contacts(result, records)
    return [*rows, *access, *contacts], [*diags, *cdiags], [*gaps, *cgaps]


def cables_tsv(result, row_of) -> str:
    """W1's cables cut list (`cable_export.cut_list`) as it writes it, its cable rows given the BOM id of their stock
    row (`row_of`, by path); "" where the build has no cables or ran no checks."""
    from aicad.cables.kernel.harness import _clips, _records, _warnings, cut_list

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
            out.append(_id(row_of, cells[0]) + "\t" + line)
        else:
            table = table and bool(line)
            out.append(line)
    return "\n".join(out)
