"""The fab pack's BOM (F1 spec §1, plan Task 4): the rows of a built tree, every fact read from the build.

- made parts: one row per `_same_body` class across the whole tree (same process, material and colour, `own_row` never
  merged), machined, printed, sheet and moulded, each with its blank in the shop frame (`shop_frame`; a printed or
  moulded part's box) and its file;
- bought parts: one row per designation (the spec's name, or its model) and colour, with the material the part itself
  names, and the `buy` records' rows; a part that comes with another (`supplied_with`: a ball nut on its screw) names
  it in `comes_with`;
- fasteners: `fab_screws`' rows, a zero row where a kind is absent, what a bought part brings as `comes_with` rows;
- stock by length: rails, ball screws, chains and extrusions by their length, belts by theirs; cables by the metre (or by their given
  length) from `cables_ok`'s records, a gap where the build ran no checks.

Kernel: it reads the evaluated build (`aicad.fab.bom` is the pure side)."""
import re
from dataclasses import dataclass, field, replace

from aicad.core.units import Quantity
from aicad.colour import colour_of, parse as parse_colour
from aicad.fab.bom import Row, ids, key as row_key
from aicad.fab.gaps import FabGap
from aicad.kernel.fab_screws import WASHERS, _clips, _short, clip_screws, fasteners, screw_rows, supplied_rows
from aicad.kernel.shop_frame import file_label
from aicad.core.part_fields import optional
from aicad.traits import has

NO_SOURCE = "your own (no source given)"
NO_SPEC = "no spec: the part's own model"


def _leaves(node, parent=None):
    """`(node, its parent)` for every part with a body of its own below `node`, in tree order (a Tool included: a
    cutter is bought, unless its class says `bought = False`: a weld cope's envelope); a reference part's subtree is
    no part of it (`_references`)."""
    if optional(node.part, "reference"):
        return
    if node.local_body is not None and optional(node.part, "bought"):
        yield node, parent
    for child in node.children.values():
        yield from _leaves(child, node)


def _references(root) -> tuple[list, dict]:
    """`(rows, {path: row index})`: the reference parts (`reference = True`: what the design is built around, not
    supplied), one row per designation, `reference, not supplied` in its note and its given mass where it has one."""
    groups: dict = {}

    def walk(node):
        if optional(node.part, "reference"):
            groups.setdefault(_designation(node.part), []).append(node)
            return
        for child in node.children.values():
            walk(child)

    walk(root)
    rows, at = [], {}
    for i, (name, got) in enumerate(groups.items()):
        weighs = optional(got[0].part, "weighs")
        note = "reference, not supplied" + ("" if weighs is None else f"; {weighs.value:g}g given")
        rows.append(Row("", "reference", name, len(got), "each", "none", "", "", "",
                        _joined(_label(root, n) for n in got), "model", note))
        at.update(dict.fromkeys((n.part.path for n in got), i))
    return rows, at


def _label(root, node) -> str:
    """A part's name in `used on`: its pattern's path where it is one of a pattern (`rails`), else its own."""
    made = node.part.__dict__.get("_pattern")
    return _short(root, made[0].path if made else node.part.path)


def _joined(labels) -> str:
    return ", ".join(dict.fromkeys(labels))


def _words(cls_name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", " ", cls_name).lower()


def _designation(part) -> str:
    """A bought part's BOM name: its `designation`, else its spec's `model` where set, else the spec's `name`, else its
    class."""
    given = getattr(part, "designation", None)
    if given:
        return given
    spec = optional(part, "spec")
    if spec is None:
        return type(part).__name__
    model = getattr(spec, "model", "")
    return model if isinstance(model, str) and model else str(getattr(spec, "name", spec))


def _spec_source(part) -> str:
    """A bought part's source: an electrical spec's `origin` (its row's `Source`), else its spec's first sourced value's `Source` (its URL first, then its title and place), else
    the spec's own source text, else the plain statement that it has none."""
    spec = optional(part, "spec")
    if spec is None:
        given = getattr(part, "bought_source", None)  # a part of your own states its source
        if given is None or given == "":
            return NO_SPEC
        url = getattr(given, "url", None)
        return f"{url} ({given})" if url else str(given)
    origin = getattr(spec, "origin", None)  # W3: an electrical spec's row source (switch, supply, driver, controller)
    if origin is not None and hasattr(origin, "title"):
        return f"{origin.url} ({origin})" if origin.url else str(origin)
    try:
        for value in spec.values().values():
            src = getattr(value, "source", None)
            if src is not None:
                return f"{src.url} ({src})" if src.url else str(src)
    except (AttributeError, TypeError):
        pass
    own = getattr(spec, "source", "")
    return str(own) if own else NO_SOURCE


def _material(name: str) -> str:
    return name.removeprefix("aluminium_")


def _colour(part) -> str:
    """A part's colour as the BOM shows it (`aicad.colour.parse`'s name), empty where none is set."""
    given = colour_of(part)
    return "" if given is None else parse_colour(given)[0]


def _bought_material(part) -> str:
    """A bought part's material where the part itself (its class or its call) names one (a LEGO brick's ABS, which its
    mass is read in); empty where it only inherits one from an owner or the project, which says what the made parts
    are, not what a bought one is, and empty for a pseudo-material (a motor's `stepper_motor`: an effective density its
    mass is read in, not what it is made of)."""
    from aicad.materials import material
    from aicad.process import _declared

    value, where = _declared(part, "material")
    if where is not part or not isinstance(value, str):
        return ""
    found = material(value)
    return "" if found is not None and found.family == "pseudo" else _material(value)


def _blank(node, frame, process: str, material: str, profile=None) -> str:
    """A made part's blank as `X x Y x Z mm, how` in its shop frame; a part with no shop frame (printed) its box in its
    own axes and how it is made (its process's `unframed`: "printed", "moulded"); then its process's `blank` words it
    (`aicad.process.Process.blank`: a sheet part's flat, `W x H mm flat from T mm sheet`; a turned part's bar)."""
    from aicad.kernel.shop_frame import _box_corners
    from aicad.process import named, processes

    entry = processes().get(process)
    if frame is None:
        pts = _box_corners(node.local_body.shape)
        size = [max(p[i] for p in pts) - min(p[i] for p in pts) for i in range(3)]
        text = f"{size[0]:g} x {size[1]:g} x {size[2]:g} mm, {entry.unframed if entry is not None else 'printed'}"
    else:
        x, y, z = (round(v, 2) + 0.0 for v in frame.size)
        text = f"{x:g} x {y:g} x {z:g} mm"
    if entry is not None and entry.blank is not None:
        text = named(entry.blank)(node, frame, text, material, profile)
    return text


def _made(root, leaves, profile):
    """The made rows: `(rows, the extension each file takes, each group's part paths)`, grouped by `_same_body`."""
    from aicad.kernel.export import _same_body
    from aicad.kernel.shop_frame import shop_frame
    from aicad.process import material_of, part_file_of, process_of, processes

    groups: list = []
    for node, _ in leaves:
        process = process_of(node.part, profile).value
        # a made row for each part the pack writes a file for (`part_file_of`): the profile's [cnc] shop makes none
        # machined; a sheet part is made from its flat (the PC case); a moulded part is made in its mould (the tire's
        # rubber, the drill's housing)
        ext = part_file_of(node.part, profile)
        if ext is None:
            continue
        material = material_of(node.part, profile).value
        colour = _colour(node.part)
        own = bool(node.part.own_row)
        for g in groups:
            if (g["process"], g["material"], g["colour"]) == (process, material, colour) and not own and \
                    not g["own"] and _same_body(g["nodes"][0], node):
                g["nodes"].append(node)
                break
        else:
            groups.append({"process": process, "material": material, "colour": colour, "own": own, "nodes": [node],
                           "ext": ext})
    rows, exts, members = [], [], []
    for g in groups:
        first = g["nodes"][0]
        printed = g["ext"] == "stl"
        # a printed part, or one whose process has no shop frame (moulded), has none: its blank is its box in its own
        # axes (`_blank`)
        frame = None if printed or processes()[g["process"]].own_axes else shop_frame(first, profile)
        label = _short(root, first.part.path)
        material = _material(str(g["material"] or ""))
        rows.append(Row("", "made", first.part.designation or label, len(g["nodes"]), "each", g["process"], material,
                        _blank(first, frame, g["process"], str(g["material"] or ""), profile), "",
                        _joined(_label(root, n) for n in g["nodes"]), "model", first.part.graded_note(), None,
                        None if frame is None else {"rotation": [list(r) for r in frame.rotation],
                                                    "shift": list(frame.shift)}, g["colour"]))
        exts.append((label, g["ext"]))
        members.append([n.part.path for n in g["nodes"]])
    return rows, exts, members


def _cable_records(result) -> dict:
    """`cables_ok`'s records by cable path (`cable_export._records`), none where the build ran no checks."""
    from aicad.cables.kernel.harness import _records

    try:
        return _records(result)[0]
    except (AttributeError, KeyError, TypeError):
        return {}


def belt_length(node, parent) -> float | None:
    """A `mech.Belt`'s length to buy (mm), solved in its assembly (`parent`) as placed: an open belt's cut (its path
    and both clamps' engagement, in whole teeth: `Solved.purchase`, belt_ok's), a closed loop's pitch length; None for
    any other part. F1 Task 11: a belt is bought by its length, so it is a stock row and a cut-list row."""

    if not has(node.part, "belt") or parent is None:
        return None
    from aicad.kernel.belts import solve_belt

    return round(solve_belt(parent, node.part).purchase, 1)


def _bought(root, leaves, result, profile):
    """`(bought rows, stock rows, host of each, where each bought part is)`: the drawn bought parts grouped by
    designation, a part with a `length` (rail, ball screw, chain, extrusion) as stock by that length, cables by the
    metre; `hosts[key]` the keys of the rows a row comes with; `at[path]` a part's row key; and the gaps."""
    from aicad.process import machined, process_of

    bought: dict = {}
    stock: dict = {}
    hosts: dict = {}
    at: dict = {}
    gaps: list = []
    records = _cable_records(result)
    nodes: dict = {}
    for node, parent in leaves:
        part = node.part
        if process_of(part, profile).value != "none" or machined(part, profile):
            continue
        if has(part, "sheath"):  # sheaths spec §1: its cables are listed, its ties are its clips' rows
            continue
        label = _label(root, node)
        if has(part, "cable"):
            spec = str(getattr(optional(part, "spec"), "name", type(part).__name__))
            rec = records.get(part.path)
            if rec is None:
                key, name, unit, qty = ("stock", f"{spec} cable"), f"{spec} cable", "each", 1.0
                gaps.append(FabGap(_short(root, part.path), f"{spec} cable: its length is read from cables_ok's record, "
                                                         f"and this build ran no checks",
                                "build with checks (aicad build FILE), then export"))
                note = "length unread: the build ran no checks"
            else:
                given = rec["given"].value
                if given != "":
                    mm = getattr(given, "value", given)
                    name = f"{spec} cable {mm:g}mm"
                    key, unit, qty = ("stock", name), "each", 1.0
                    note = "given length, not cut"
                else:
                    name, unit = f"{spec} cable", "m"
                    key = ("stock", name)
                    qty = (rec["cut"].value.value + rec["band"].value.value) / 1000
                    note = "metres: each cut plus its A-620 band"
            entry = stock.setdefault(key, {"name": name, "unit": unit, "qty": 0.0, "labels": [], "part": part,
                                           "note": note, "stock": "cut to length"})
            entry["qty"] += qty
            entry["labels"].append(label)
            at[part.path] = key
            nodes[part.path] = (key, node, parent)
            continue
        length = optional(part, "length")
        base = _designation(part)
        colour = _colour(part)
        hue = (colour,) if colour else ()  # alike parts of two colours are two rows (`aicad.fab.bom.key`)
        belt = belt_length(node, parent)
        if belt is not None:  # a belt by its length: an open one cut from a reel, a closed loop as one
            loop = node.part.closed
            name = f"{base} {_words(type(part).__name__)} {belt:g}mm{' loop' if loop else ''}"
            key = ("stock", name, *hue)
            entry = stock.setdefault(key, {"name": name, "unit": "each", "qty": 0, "labels": [], "part": part,
                                           "note": "" if loop else "open: its path and both clamps' engagement",
                                           "stock": "a closed loop" if loop else "cut to length"})
        elif isinstance(length, Quantity) and not optional(part, "sold_by_size"):
            # (hardware spec §2: a bolt's or a sleeve's length is in its designation, a row of its own, not stock)
            name = f"{base} {_words(type(part).__name__)} {length.value:g}mm"
            key = ("stock", name, *hue)
            entry = stock.setdefault(key, {"name": name, "unit": "each", "qty": 0, "labels": [], "part": part,
                                           "note": "", "stock": f"{length.value:g}mm uncut"})
        else:
            key = ("bought", base, *hue)
            entry = bought.setdefault(key, {"name": base, "unit": "each", "qty": 0, "labels": [], "part": part,
                                            "note": part.graded_note(), "stock": ""})
        entry["colour"] = colour
        entry["qty"] += 1
        entry["labels"].append(label)
        if entry["qty"] == 1 and _spec_source(part) in (NO_SOURCE, NO_SPEC):  # a row with no source is a gap (Principle 1)
            gaps.append(FabGap(_short(root, part.path), f"{entry['name']}: no source for this bought part",
                            "give its spec a Source (a datasheet or catalogue page), or a part of your own "
                            "bought_source=Source(...)"))
        if entry["qty"] == 1:  # what the part says the model does not check of it
            said_all = getattr(part, "not_checked", ()) or ()
            # fab gaps 2026-11-07: a lone string is one note, never a line per character
            for said in ((said_all,) if isinstance(said_all, str) else said_all):
                gaps.append(FabGap(_short(root, part.path), f"{entry['name']}: not checked: {said}",
                                "check it at assembly (the part's own not_checked note)"))
        at[part.path] = key
        nodes[part.path] = (key, node, parent)
    for path, (key, node, parent) in nodes.items():
        owner = getattr(node.part, "supplied_with", None)
        if not owner:
            continue
        mine = [c for c in (parent.children.values() if parent is not None else ())]
        found = [c.part.path for c in mine if owner in {k.__name__ for k in type(c.part).__mro__}]
        if not found:
            found = [p for p, (_, n, _) in nodes.items() if owner in {k.__name__ for k in type(n.part).__mro__}][:1]
        for host in found:
            hosts.setdefault(key, []).append(nodes[host][0])
    rows = {}
    for kind, table in (("bought", bought), ("stock", stock)):
        for key, e in table.items():
            qty = e["qty"] if isinstance(e["qty"], int) or e["unit"] != "each" else int(e["qty"])
            qty = qty if isinstance(qty, int) else round(qty, 3)
            rows[key] = Row("", kind, e["name"], qty, e["unit"], "none", _bought_material(e["part"]), e["stock"], "",
                            _joined(e["labels"]), _spec_source(e["part"]), e["note"], colour=e.get("colour", ""))
    return ([rows[k] for k in bought], [rows[k] for k in stock], hosts, at, gaps)


def _buys(root, profile) -> list:
    """The `buy` records of every part in the tree (`records_of`), in tree order, one row per (designation, unit)."""
    from aicad.fab.declare import Buy
    from aicad.kernel.measure import records_of

    merged: dict = {}

    def walk(node):
        for record in records_of(node):
            if isinstance(record, Buy):
                key = (record.designation, record.unit)
                note = record.why + (f" ({record.spec})" if record.spec else "")
                where = _short(root, node.part.path) if node is not root else ""
                if key in merged:
                    row = merged[key]
                    merged[key] = replace(row, qty=row.qty + record.qty,
                                          used_on=_joined(w for w in [*row.used_on.split(", "), where] if w),
                                          note=row.note if note in row.note else f"{row.note}; {note}")
                else:
                    merged[key] = Row("", "bought", record.designation, record.qty, record.unit, "none", "", "", "",
                                      where, "declared", note)
        for child in node.children.values():
            walk(child)

    walk(root)
    return list(merged.values())


def _wiring_rows(root) -> list:
    """The landings' link wires and twin ferrules (`fab.wiring.sundries`), group "wiring", last in
    their kinds (the other rows' ids unchanged)."""
    from aicad.fab.bom import WIRING_GROUP
    from aicad.electrics.wiring_tables import sundries
    from aicad.kernel.measure import nets_for

    return [Row("", kind, name, qty, "each", "none", "", "cut to length" if kind == "stock" else "", "", where, src,
                note, group=WIRING_GROUP) for kind, name, qty, where, src, note in sundries(nets_for(root.part))]


def _fastener_rows(root, profile):
    """`(rows, the part path each comes with, gaps, screws, clips, diagnostics, clip reach, placed bolts by joint)`: `fab_screws`' fasteners as BOM rows,
    with a zero row for the screws and the washers a model lacks; `screws` and `clips` the `ScrewRow`s they came from;
    `diagnostics` the screws' `fab-screw-length` findings (a screw no stock length fits is one, not a gap: the pack
    lists it through the model's allows)."""
    diags: list = []
    placed_on: dict = {}
    screws, gaps = screw_rows(root, profile, diags, placed_on)
    clips = clip_screws(root)
    specs = {clip.path: clip.spec.name for clip, _ in _clips(root)}  # the gap names the clip's spec
    from aicad.cables.kernel.clip_reach import clip_screw_reach

    # fab gaps 2026-11-07: each clip screw's key cut against the finished machine (`kernel.clip_reach`); a gap only
    # where a part stays in its way after three are taken out
    reached = {r.clip: r for r in clip_screw_reach(root)}
    for c in clips:
        spec = specs.get(c.path_a, "its clip")
        where = _short(root, c.path_a)
        r = reached.get(c.path_a)
        if r is not None and r.blocked is not None:
            gaps.append(FabGap(where, f"{c.screw.name} screw of {where} ({spec}): its key is blocked by {r.blocked} "
                                   f"in the finished machine"
                                   + (f", past {', '.join(r.before)}" if r.before else ""),
                            f"move the clip clear of {r.blocked}, or screw it down before {r.blocked} goes on and "
                            f"check by hand that a {c.screw.name} key reaches it there"))
        elif r is None:
            gaps.append(FabGap(where, f"{c.screw.name} screw of {where} ({spec}): its head's place is not read, so "
                                   f"no key was tried on it",
                            f"check by hand that a {c.screw.name} driver reaches it with the parts around it fitted"))
        if c.length is None:
            gaps.append(FabGap(where, f"{c.screw.name} screw of {where} ({spec}): length to suit, {spec}'s base "
                                   f"thickness at its hole is unpublished",
                            f"ClipSpec(base=<its thickness at the hole>) on {spec} gives it a stock length by rule C"))
    found = fasteners(screws, clips, supplied_rows(root))
    rows, comes = [], []
    from aicad.process import named, processes

    placed = _placed_hardware(root)  # hardware spec §2: placed bolts and washers are bought rows of their own
    if "washer" in placed:
        found = [f for f in found if f.designation != WASHERS]
    if not any(f.head is not None for f in found) and "fastener" not in placed:
        rows.append(Row("", "fastener", "screws: 0, none in the model", 0, "each", "", "", "", "", "", "model"))
        comes.append(None)
    for f in found:
        if f.designation == WASHERS:
            rows.append(Row("", "fastener", f"{WASHERS}: 0, none in the model", 0, "each", "", "", "", "", "",
                            "model"))
            comes.append(None)
            continue
        rows.append(Row("", "fastener", f.designation, f.qty, "each", "", "", "", "", ", ".join(f.joints), f.source,
                        f.note))
        comes.append(f.comes_with)
    for hook in dict.fromkeys(p.bom for p in processes().values() if p.bom is not None):
        for row in named(hook)(root, profile):  # each process's own rows (`Process.bom`: the shed's timber nails)
            rows.append(row)
            comes.append(None)
    return rows, comes, gaps, screws, clips, diags, reached, placed_on


def _placed_hardware(root) -> set:
    """The kinds of pivot hardware placed as parts below `root` (`aicad.parts.fasteners`: "fastener", "nut",
    "washer", "sleeve"): the fastener rows' "none in the model" says nothing of them."""
    out = set()

    def walk(node):
        kind = optional(node.part, "hardware_kind")
        if kind and node.body is not None:
            out.add(kind)
        for child in node.children.values():
            walk(child)

    walk(root)
    return out


@dataclass(frozen=True)
class Bom:
    """What `bom_build` read: `rows` (with ids), `gaps`, `row_of` (a part's path to its row, for every part with one:
    made, bought and stock; one map for every writer, so a file name, a hole table, a cut row and a build step all use
    the same id), `members` (a made row's id to the paths of the instances it covers, the first the one its file is
    written from), `screws` and `clips` (`fab_screws`' rows the fasteners came from), `fastener_ids` (a fastener
    designation to its F id), `diagnostics` (the screws' `fab-screw-length` findings, which the pack passes through
    the model's allows), `clip_reach` (each screwed clip's screw reached in the finished machine) and `placed_on` (a
    joint `"<through>|<into>|<screw>"` whose screws are placed bolts, parts with rows of their own: their paths)."""

    rows: list
    gaps: list
    row_of: dict = field(default_factory=dict)
    members: dict = field(default_factory=dict)
    screws: list = field(default_factory=list)
    clips: list = field(default_factory=list)
    fastener_ids: dict = field(default_factory=dict)
    diagnostics: list = field(default_factory=list)
    clip_reach: dict = field(default_factory=dict)  # a clip's path to its `kernel.clip_reach.ClipReach`
    placed_on: dict = field(default_factory=dict)  # a joint's screws that are placed bolts: the bolts' paths


def bom_build(result, profile) -> Bom:
    """The BOM of `result`'s build and the maps the pack's other writers share (`Bom`). Reads the build; changes
    nothing."""
    root = result.built
    leaves = list(_leaves(root))
    made, exts, member_paths = _made(root, leaves, profile)
    drawn, stock, hosts, at, gaps = _bought(root, leaves, result, profile)
    fast, comes, fgaps, screws, clips, diags, reached, placed_on = _fastener_rows(root, profile)
    buys = _buys(root, profile)
    refs, ref_at = _references(root)
    rows = [*made, *drawn, *buys, *fast, *stock, *_wiring_rows(root), *refs]
    first_fastener = len(made) + len(drawn) + len(buys)
    # ids by kind in this order, then each made part's file and what each row comes with, which name an id
    done = ids(rows)
    by_key: dict = {}
    for r in done:
        if r.kind in ("bought", "stock") and r.source != "declared":
            by_key.setdefault(row_key(r), r)
    out = []
    for i, r in enumerate(done):
        if r.kind == "made":
            label, ext = exts[i]
            r = replace(r, file=f"parts/{r.id}-{file_label(label)}.{ext}")
        elif r.kind in ("bought", "stock") and r.source != "declared":
            keys = hosts.get(row_key(r))
            if keys:
                r = replace(r, comes_with=", ".join(dict.fromkeys(
                    f"{by_key[k].id} {by_key[k].designation}" for k in keys if k in by_key)) or None)
        elif r.kind == "fastener":
            path = comes[i - first_fastener]
            if path is not None:
                host = by_key.get(at.get(path))
                r = replace(r, comes_with=f"{host.id} {host.designation}" if host else _short(root, path),
                            source=f"comes with {host.id}" if host else r.source)
                twin = next((j for j, o in enumerate(out) if o.kind == "fastener" and o.comes_with == r.comes_with
                             and o.designation == r.designation), None)
                if twin is not None:  # five feet's studs are one row, "used on" their feet
                    o = out[twin]
                    out[twin] = replace(o, qty=o.qty + r.qty, used_on=_joined([*o.used_on.split(", "), r.used_on]))
                    continue
        out.append(r)
    final = ids(out)  # fasteners merged above are renumbered; comes_with names B and C ids, unchanged
    keyed = {row_key(r): r for r in final if r.kind in ("bought", "stock") and r.source != "declared"}
    row_of, members = {}, {}
    for row, paths in zip(final, member_paths):  # the made rows come first, in the groups' order
        members[row.id] = list(paths)
        row_of.update(dict.fromkeys(paths, row))
    for path, key in at.items():
        row_of[path] = keyed[key]
    every_ref = [r for r in final if r.kind == "reference"]
    row_of.update({path: every_ref[i] for path, i in ref_at.items()})
    fastener_ids = {r.designation: r.id for r in final if r.kind == "fastener"}
    return Bom(final, [*gaps, *fgaps], row_of, members, screws, clips, fastener_ids, diags, reached, placed_on)


def bom_rows(result, profile) -> tuple[list[Row], list[FabGap]]:
    """The BOM of `result`'s build: its rows with ids (made, bought, fasteners, stock by length) and the gaps (a value
    the pack could not fill). Reads the build; changes nothing."""
    bom = bom_build(result, profile)
    return bom.rows, bom.gaps
