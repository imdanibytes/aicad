"""The fab pack's timber (the garden shed): for every assembly with timber members (`process = "timber"`,
`aicad.kits.framing`), `timber.md`.

- **The cut list**: each member with its BOM id, its stock (section and grade, the timber card's), the length to cut
  (its longest edge), how each end is cut (square, or angled and what it is trimmed to) and its notches.
- **The lengths to buy**: each section's pieces laid out on the lengths it is sold in (`framing_rules.lay_out`: first
  fit decreasing, a saw kerf between pieces and an end trim on each length), each length with its pieces and offcut,
  and the metres bought against the metres used.
- **The nail schedule**: each nail joint, what it joins, its nails, and the nails to buy by size.
- **The framing anchors**: each `framing.tie`, its anchor, what it ties and its nails, and the anchors by kind.

The members' moisture content, treatment and the order of erection are not given: `timber.md` says so."""
from pathlib import Path

from aicad.kits.framing import framing_rules as rules
from aicad.core.graph import walk as _walk
from aicad.kernel.common import short_path

INDEX = "timber.md"
# the pack's README rows for what `pack` writes
README = (("timber.md", "the timber members' cut list (section, grade, length, ends, notches), the lengths to buy "
                        "laid out with a saw kerf, the nail schedule and the framing anchors"),)


def joints(root) -> list:
    """`(assembly built, call name, kind, a part, b part, args)` of every framing kit joint in `root`'s tree."""
    from aicad.kits.framing import joints_of

    out = []
    for n in _walk(root):
        if n.part.kind == "assembly":
            out += [(n, *j) for j in joints_of(n.part)]
    return out


def members(root, profile) -> list:
    """The built nodes of `root`'s timber members (`framing.Member`, with a body), in tree order."""
    from aicad.kits.framing import Member

    return [n for n in _walk(root) if isinstance(n.part, Member) and n.local_body is not None]


def _short(root, p) -> str:
    return short_path(root, p.path)


def cuts_of(root) -> dict:
    """`member part -> [(kind, other part, args)]`: the notches, trims and end cuts the framing kit made on each
    member (an end cut's other part is the member itself; its args name the end and the cut)."""
    out: dict = {}
    for _, _, kind, a, b, args in joints(root):
        if kind in ("notch", "trim", "end_cut"):
            out.setdefault(a, []).append((kind, b, args))
    return out


def nail_totals(root) -> dict:
    """`size -> (count, [joint paths])` of every `framing.nail` in `root`'s tree, by nail size."""
    out: dict = {}
    for asm, name, kind, a, b, args in joints(root):
        if kind != "nail":
            continue
        count, where = out.get(args["size"], (0, []))
        out[args["size"]] = (count + args["nails"], where + [_short(root, asm.part) + "." + name
                                                          if asm is not root else name])
    return out


def bom_rows(root, profile) -> list:
    """The timber process's BOM rows (`aicad.process.Process.bom`): every `framing.nail` in `root`'s tree, a fastener
    row per nail size (`nail_totals`), with the joints that use it."""
    from aicad.fab.bom import Row

    return [Row("", "fastener", f"round wire nail {size.replace('x', ' x ')}mm (EN 10230-1)", count, "each", "", "", "",
                "", ", ".join(where), "model", f"bright or galvanised; {rules.NAIL_SIZES.title}")
            for size, (count, where) in nail_totals(root).items()]


def skew_schedule(root) -> list:
    """The lines of `timber.md`'s skew nails: where each goes (`aicad.kits.framing.kernel.framing_measured.skew_lines`, read from the
    members as built): the face of the member it is driven through, where it starts and which way it runs (mm and a
    unit direction, in the axes of the assembly that made the joint), and its length in each member."""
    from aicad.kits.framing.kernel.framing_measured import skew_lines
    from aicad.kernel.units import resolve

    rows = []
    for asm, name, kind, a, b, args in joints(root):
        if kind != "nail" or not args["skew"]:
            continue
        joint = _short(root, asm.part) + "." + name if asm is not root else name
        try:
            got = skew_lines(resolve(asm, a, None, named=False), resolve(asm, b, None, named=False), a, b,
                             args["nails"], args["size"])
        except Exception as e:  # noqa: BLE001: a joint OCCT or the checks fail on is named, not dropped
            rows.append(f"| {joint} | - | not placed: {type(e).__name__} | | | | |")
            continue
        if got["problem"]:
            rows.append(f"| {joint} | - | not placed: {got['problem']} | | | | |")
            continue
        for i, x in enumerate(got["lines"], start=1):
            start = ", ".join(f"{c:.0f}" for c in x["start"])
            way = ", ".join(f"{c:.2f}" for c in x["dir"])
            rows.append(f"| {joint} | {i} | {'+' if x['side'] > 0 else '-'} side of `{_short(root, a)}` | ({start}) | "
                        f"({way}) | {x['in_a']:.0f} | {x['in_b']:.0f} |")
    if not rows:
        return []
    return ["", "### Skew nails", "",
            f"Each skew (toe) nail is started a third of its length from the joint on a side face of the member it "
            f"goes through, on alternate faces, at {rules.SKEW_DEG:g}deg to the square of the joint "
            f"({rules.SKEW.title}). The table gives where it starts (mm) and the way it runs, in the axes of the "
            f"assembly that made the joint (a wall's or the floor's own, for a joint inside it), and its length in "
            f"each member (mm), read from the members as cut.", "",
            "| joint | nail | face | start (x, y, z) | toward | in through | in into |", "|---|---|---|---|---|---|---|",
            *rows]


def _facts(root, node, profile) -> dict:
    from aicad.kits.framing.kernel.timber_lints import describe
    from aicad.process import MATERIALS, material_of

    name = material_of(node.part, profile).value
    d = describe(node.part, node.local_body.shape, MATERIALS.get(name) if isinstance(name, str) else None)
    trims = {}
    notches = []
    free = {}  # an end cut's end (0 its start, 1 its end) -> how
    for kind, other, args in cuts_of(root).get(node.part, []):
        if kind == "notch":
            notches.append(_short(root, other))
        elif kind == "end_cut":
            free[0 if args["end"] == "a" else 1] = args["cut"]
        else:
            trims.setdefault("to", []).append(_short(root, other))
    words = list(d["ends"])
    for i, cut in free.items():
        words[i] += f", cut {cut}"
    if trims.get("to"):  # name what the angled ends are cut to (not an end cut's)
        ends = [i for i in (0, 1) if i not in free]
        angled = [i for i in ends if words[i] != "square"] or ends[-1:]
        for i, other in zip(angled, trims["to"]):
            words[i] += f", trimmed to {other}"
    d["words"] = words
    d["notches"] = notches
    return d


def drawing_notes(root, node, parent, bom, profile) -> tuple[list, set]:
    """The timber process's drawing hook (`aicad.process.Process.drawing`): a timber member's notes on its drawing and
    the feature paths they give: `(notes, covered)`. `TIMBER:` its stock
    and the length to cut; `START:` and `END:` how each end is cut; `NOTCHES:` what it is notched over (drawings,
    round two: each notch's seat and plumb cut are dimensioned in the view that sees it end on, from the region it
    removes, `kernel.drawing_regions`). `covered`: none since round two (the kit's notches and trims are dimensioned,
    so the `undimensioned-feature` lint asks of them). Nothing for any other part."""
    from aicad.kits.framing import Member

    part = node.part
    if not isinstance(part, Member) or node.local_body is None:
        return [], set()
    d = _facts(root, node, profile)
    out = [f"TIMBER: {d['section']}, cut {d['cut']} long (its longest edge)", f"START: {d['words'][0]}",
           f"END: {d['words'][1]}"]
    if d["notches"]:
        out.append(f"NOTCHES: over {', '.join(d['notches'])}: seat and plumb cut as dimensioned; check each against "
                   f"the member it sits on")
    return out, set()


def write_timber(root, bom, profile) -> tuple[str, list]:
    """`(timber.md text, gaps)`: "" when `root` has no timber member."""
    from aicad.fab.gaps import FabGap

    nodes = members(root, profile)
    if not nodes:
        return "", []
    gaps = []
    lines = [f"# Timber of {root.part.path}", "",
             "The timber members' cut list, the lengths to buy and the nail schedule, read from the checked model "
             "(`aicad.kits.framing`, the `timber` card's stock). Lengths in mm; each is the member's longest edge, "
             "measured off the stock.", "",
             "## Cut list", "",
             "| id | member | stock | cut (mm) | start | end | notched over | mass (kg) |",
             "|---|---|---|---|---|---|---|---|"]
    by_section: dict = {}
    pieces: dict = {}
    for n in nodes:
        p = n.part
        d = _facts(root, n, profile)
        r = bom.row_of.get(p.path)
        mass = f"{d['mass'] / 1000:.2f}" if d["mass"] is not None else ""
        lines.append(f"| {r.id if r else ''} | `{_short(root, p)}` | {d['section']} | {d['cut']} | {d['words'][0]} | "
                     f"{d['words'][1]} | {', '.join(f'`{x}`' for x in d['notches']) or '-'} | {mass} |")
        by_section.setdefault(d["section"], (p.spec, []))[1].append(d["cut"])
        key = (d["section"], d["cut"], d["words"][0], d["words"][1], bool(d["notches"]))
        pieces[key] = pieces.get(key, 0) + 1
    lines += ["", "## Pieces to cut", "", "| stock | cut (mm) | start | end | notched | qty |", "|---|---|---|---|---|---|"]
    lines += [f"| {s} | {c} | {a} | {b} | {'yes' if n else 'no'} | {q} |"
              for (s, c, a, b, n), q in sorted(pieces.items(), key=lambda kv: (kv[0][0], -kv[0][1]))]
    longest = profile.settings("timber").longest if profile is not None else None
    cap = longest.value if longest is not None else None
    capped = f", none longer than {cap / 1000:g}m (`[timber] longest`) where its pieces allow" if cap is not None else ""
    lines += ["", "## Lengths to buy", "",
              f"Each section's pieces laid out on the lengths it is sold in ({rules.CUT_LIST.title}: first fit "
              f"decreasing, a {rules.KERF:g}mm kerf between pieces, {rules.END_TRIM:g}mm trimmed off each end), each "
              f"length the shortest sold that holds its pieces{capped}.", "",
              "| stock | length (m) | qty | pieces (mm) | offcut (mm) |", "|---|---|---|---|---|"]
    total_bought = total_used = 0.0
    over = []
    for section, (spec, cuts) in by_section.items():
        stock = [q.value for q in spec.stock_lengths] if spec is not None else []
        if not stock:
            gaps.append(FabGap(section, f"{section}: no stock lengths known", "use a timber card stock"))
            continue
        laid = rules.lay_out(cuts, stock, cap)
        over += [(section, x) for x in rules.over_longest(laid, cap)]
        groups: dict = {}
        for length, ps in laid:
            if length is None:
                gaps.append(FabGap(section, f"a {ps[0]}mm piece of {section} is longer than the longest length sold "
                                         f"({max(stock) / 1000:g}m)", "splice it over a support, or buy longer stock"))
                continue
            key = (length, tuple(ps))
            groups[key] = groups.get(key, 0) + 1
            total_bought += length
            total_used += sum(ps)
        for (length, ps), q in sorted(groups.items(), key=lambda kv: (-kv[0][0], kv[0][1])):
            off = length - sum(ps) - rules.KERF * (len(ps) - 1) - 2 * rules.END_TRIM
            lines.append(f"| {section} | {length / 1000:g} | {q} | {' + '.join(str(x) for x in ps)} | {off:.0f} |")
    lines += ["", "| stock | lengths | metres |", "|---|---|---|"]
    for section, (spec, cuts) in by_section.items():
        if spec is None:
            continue
        laid = [x for x in rules.lay_out(cuts, [q.value for q in spec.stock_lengths], cap) if x[0] is not None]
        lines.append(f"| {section} | {len(laid)} | {sum(x[0] for x in laid) / 1000:g} |")
    if total_bought:
        lines += ["", f"Bought {total_bought / 1000:g}m, cut {total_used / 1000:.2f}m: "
                      f"{100 * (1 - total_used / total_bought):.0f}% offcut and kerf."]
    for section, (length, ps) in over:
        lines += ["", f"A {length / 1000:g}m length of {section} is over `[timber] longest` ({cap / 1000:g}m): "
                      f"{' + '.join(str(x) for x in ps)}mm needs it (or a splice over a support)."]
    nails = nail_totals(root)
    if nails:
        lines += ["", "## Nail schedule", "", "| joint | through | into | nails | how |", "|---|---|---|---|---|"]
        for asm, name, kind, a, b, args in joints(root):
            if kind != "nail":
                continue
            joint = _short(root, asm.part) + "." + name if asm is not root else name
            lines.append(f"| {joint} | `{_short(root, a)}` | `{_short(root, b)}` | {args['nails']} x {args['size']}mm "
                         f"| {'skew (below)' if args['skew'] else 'square'} |")
        lines += skew_schedule(root)
        lines += ["", "| nail (d x length, mm) | count | mass (kg) |", "|---|---|---|"]
        for size, (count, _) in nails.items():
            d, length = rules.nail(size)
            lines.append(f"| {size} | {count} | {count * rules.nail_mass(d, length) / 1000:.2f} |")
        lines += ["", f"Bright round wire nails ({rules.NAIL_SIZES.title.split(' (')[0]}); outdoors, galvanised. "
                      f"Each nail's place is checked against the spacings of {rules.EC5_NAILS.title.split(',')[0]} "
                      f"(`framing.checks`)."]
    anchors = [(asm, name, a, b, args) for asm, name, kind, a, b, args in joints(root) if kind == "tie"]
    if anchors:
        lines += ["", "## Framing anchors", "", "| joint | anchor | ties | to | nails |", "|---|---|---|---|---|"]
        counts: dict = {}
        for asm, name, a, b, args in anchors:
            spec = rules.anchor(args["anchor"])
            joint = _short(root, asm.part) + "." + name if asm is not root else name
            lines.append(f"| {joint} | {spec.name} | `{_short(root, a)}` | `{_short(root, b)}` | {spec.nails[0]} into "
                         f"`{_short(root, a)}`, {spec.nails[1]} into `{_short(root, b)}` |")
            counts[spec.name] = counts.get(spec.name, 0) + 1
        lines += ["", "| anchor | count | uplift each (kN) | source |", "|---|---|---|---|"]
        for k, n in counts.items():
            spec = rules.anchor(k)
            kind = "safe working load" if spec.basis == "allowable" else "characteristic"
            lines.append(f"| {spec.title} | {n} | {spec.uplift / 1000:.2f} ({kind}) | {spec.source.title} |")
        lines += ["", "Each anchor's nails come with it or are bought to its maker's list (galvanised, as the anchor "
                      "is); `framing.uplift_ok` checks what each carries."]
    from aicad.kits.framing.kernel.fab_boards import board_nodes

    sheets = "" if board_nodes(root, profile) else " the cladding, roof sheathing and floor deck,"
    lines += ["", "Not given: the timber's moisture content and preservative treatment (outdoor framing is pressure "
                  f"treated), the order of erection,{sheets} and any fixing to the ground."
              + (" The sheets' cut list is `boards.md`." if not sheets else ""), ""]
    return "\n".join(lines), gaps


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.pack`): `(the text of
    `timber.md`, None: none written; whether the pack's README lists it; gaps)`."""
    text, gaps = write_timber(root, bom, profile)
    return (text or None), bool(text), gaps
