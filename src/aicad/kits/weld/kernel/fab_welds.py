"""The fab pack's welds (the bicycle frame): for every assembly that made weld kit joints (`aicad.kits.weld`),
`welds.md` and `welds/`.

- **The cut list**: each tube (`process = "tube"`) with its BOM id, its stock (`kernel.tube_lints`), the length to
  cut and how each end is cut: square, coped onto a run (its template's file and depth), slotted over a plate, or set
  in a block's socket.
- **The cope templates**, `welds/<id>-<tube>-<start|end>.svg`: each coped end unrolled round the tube's outside at
  1:1 (x the arc from the tube's own +x, the 0deg line, which `weld.tube` lays toward `up`; y how far back from the
  stock's square end the cope runs), with a 10mm square to check the print's scale. Print at 100%, wrap round the
  tube with the 0deg line on a line scribed along it, trace, and grind to the line. Both ends of a tube share the
  0deg line, so their phase is kept by the one scribed line.
- **The weld schedule**: each joint, what it joins, its weld length (`kernel.welds.joint_facts`), its dihedral range,
  the fillet's leg and its bead's metal (a cope's `weld.Bead`, g); a plate tab welded to a tube's side (`weld.tab`) by
  its weld down both sides.
- **The bends**: each bent tube's bends on a rotary-draw bender: D of bend, wall factor, the tooling and the springback
  (the angle to bend to and the die to set: `kernel.tube_lints.bends`).
- **The tube to buy**: each stock size's total cut length.

The frame's distortion and the order of tacking are not given: `welds.md` says so."""
import math
from pathlib import Path

from aicad.fab.gaps import FabGap
from aicad.core.graph import walk as _walk
from aicad.core.part_fields import optional
from aicad.traits import has

DIR = "welds"
INDEX = "welds.md"
# the pack's README rows for what `pack` writes
README = (("welds/", "each coped tube end's template at 1:1, to print, wrap on the tube's 0deg line and grind to"),
          ("welds.md", "the welded tubes' cut list (stock, cut length, each end), the weld schedule and the tube to "
                       "buy"))


def _built_of(root):
    """`part -> built` for every node of `root`'s tree."""
    return {n.part: n for n in _walk(root)}


def joints(root) -> list:
    """`(assembly built, call name, kind, branch part, onto parts, vent)` of every weld kit joint in `root`'s tree."""
    from aicad.kits.weld import joints_of

    out = []
    for n in _walk(root):
        if n.part.kind == "assembly":
            out += [(n, *j) for j in joints_of(n.part)]
    return out


def svg(points_x, depth, od: float, title: str) -> str:
    """A cope template at 1:1 in mm: the unrolled cope line, the 0deg and 360deg lines, a 10mm scale square."""
    circ = math.pi * od
    margin, top = 10.0, 18.0
    h = float(max(depth)) + top + 2 * margin + 10
    w = circ + 2 * margin
    pts = list(zip(points_x, depth)) + [(circ, depth[0])]
    line = " ".join(f"{margin + x:.3f},{top + margin + y:.3f}" for x, y in pts)
    base = top + margin + float(max(depth)) + 6
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w:.3f}mm" height="{h:.3f}mm" '
            f'viewBox="0 0 {w:.3f} {h:.3f}">\n'
            f'<rect x="0" y="0" width="{w:.3f}" height="{h:.3f}" fill="white"/>\n'
            f'<text x="{margin}" y="7" font-size="4" font-family="sans-serif">{title}</text>\n'
            f'<text x="{margin}" y="13" font-size="3" font-family="sans-serif">print at 100%; wrap with the 0deg line '
            f'on the scribed line, the stock\'s end at the top edge line; grind to the curve</text>\n'
            f'<line x1="{margin}" y1="{top + margin}" x2="{margin + circ:.3f}" y2="{top + margin}" stroke="#999" '
            f'stroke-width="0.2" stroke-dasharray="1,1"/>\n'
            f'<line x1="{margin}" y1="{top}" x2="{margin}" y2="{base:.3f}" stroke="#c00" stroke-width="0.3"/>\n'
            f'<line x1="{margin + circ:.3f}" y1="{top}" x2="{margin + circ:.3f}" y2="{base:.3f}" stroke="#c00" '
            f'stroke-width="0.3"/>\n'
            f'<text x="{margin + 1}" y="{base:.3f}" font-size="3" fill="#c00" font-family="sans-serif">0deg</text>\n'
            f'<polyline points="{line}" fill="none" stroke="black" stroke-width="0.3"/>\n'
            f'<rect x="{margin + circ / 2 - 5:.3f}" y="{base - 2:.3f}" width="10" height="10" fill="none" '
            f'stroke="black" stroke-width="0.2"/>\n'
            f'<text x="{margin + circ / 2 + 7:.3f}" y="{base + 5:.3f}" font-size="3" font-family="sans-serif">10mm'
            f'</text>\n</svg>\n')


def cut_ends(root, bom) -> tuple[dict, list, list]:
    """`(ends, templates, schedule)` of `root`'s weld kit joints: `ends` maps each tube part to how its ends are cut
    (`{0: words, 1: words, "vents": [...]}`, a coped end's words naming its template), `templates` each coped end's
    `(relative path, svg text)` and `schedule` the weld schedule's rows. Empty when `root` has no joint."""
    from aicad.kits.weld.kernel.welds import cope_ends, joint_facts, template

    memo = root.__dict__.get("_weld_cut_ends")
    if memo is not None and memo[0] is bom:  # the fab pack's drawings and welds.md read it once
        return memo[1]
    found = joints(root)
    if not found:
        return {}, [], []
    built = _built_of(root)
    root_path = root.part.path

    def short(p) -> str:
        return p.path[len(root_path) + 1:] if p.path.startswith(root_path + ".") else p.path

    ends: dict = {}  # tube part -> {end: words}
    runs: dict = {}  # tube part -> [run parts it is coped onto]
    schedule = []
    for asm, name, kind, branch, onto, vent in found:
        b = built[branch]
        facts = joint_facts(asm, kind, b, [built[o] for o in onto], name, short(branch), [short(o) for o in onto])
        for w in facts["welds"]:
            psi = "" if w["psi"] is None else f"{w['psi'][0]:.0f} to {w['psi'][1]:.0f}"
            schedule.append((short(asm.part) + "." + name if asm is not root else name, short(branch), kind,
                             w["onto"], f"{w['length']:.0f}", psi, f"{w.get('leg', facts['leg']):.2g}",
                             "; ".join(facts["problems"]), w.get("bead")))
        if kind == "cope":
            runs.setdefault(branch, []).extend(onto)
        elif kind == "tab":
            pass  # a plate welded to a tube's side: its fit is its profile (cut.md), no tube end is cut
        else:
            end = facts["welds"][0]["end"] if facts["welds"] else 0
            ends.setdefault(branch, {})[end] = (f"slotted over {short(onto[0])}" if kind == "slot" else
                                                f"in {short(onto[0])}'s socket")
        if vent:
            ends.setdefault(onto[0], {}).setdefault("vents", []).append(short(branch))
    templates = []
    for branch, rs in runs.items():
        b = built[branch]
        r = bom.row_of.get(branch.path)
        stem = f"{r.id}-{branch.name}" if r is not None else branch.name
        uniq = list(dict.fromkeys(rs))
        for end, data in cope_ends(b, [built[x] for x in uniq]).items():
            x, depth = template(end, data)
            which = ("start", "end")[end]
            rel = f"{DIR}/{stem}-{which}.svg"
            onto = ", ".join(short(uniq[i]) for i in data["runs"])
            a, b = data["ab"]
            shape = (f"Ø{branch.od.value:.4g}mm" if abs(a - b) < 1e-9 else
                     f"ovalised {2 * a:.4g} x {2 * b:.4g}mm (along x the 0deg line)")
            title = (f"{r.id + ' ' if r is not None else ''}{short(branch)}, {which}: coped onto {onto}; "
                     f"{shape}, {float(x[-1] + (x[1] - x[0])):.1f}mm round")
            templates.append((rel, svg(x, depth, branch.od.value, title)))
            ends.setdefault(branch, {})[end] = f"coped onto {onto} (`{rel}`, {float(max(depth)):.1f}mm deep)"
    root.__dict__["_weld_cut_ends"] = (bom, (ends, templates, schedule))
    return ends, templates, schedule


def drawing_notes(root, node, parent, bom, profile) -> tuple[list, set]:
    """The tube process's drawing hook (`aicad.process.Process.drawing`). A welded tube's notes on its drawing (bike
    finding 9: its bore and copes are cuts no view dimensions; the cope templates are its real shop drawing) and the
    feature paths they give: `(notes, covered)`. `TUBE:` its stock and
    the length to cut; `START:` and `END:` how each end is cut, a coped one by its 1:1 template in `welds/`; a note on
    wrapping the templates. `covered`: its own bore (the stock's) and each cope `Cut` of it in `parent` (its tools
    the weld kit's envelopes), which the `undimensioned-feature` lint then does not ask of. A slot, a socket and a
    vent drilled into it are named but not covered. Nothing for any other part."""
    from aicad.core.boolean import Cut
    from aicad.kits.weld.kernel.tube_lints import describe, shape_text, stock_text
    from aicad.kits.weld import TubeEnvelope
    from aicad.process import MATERIALS, material_of

    part = node.part
    if not has(part, "tube") or node.local_body is None:
        return [], set()
    ends = cut_ends(root, bom)[0].get(part, {})
    name = material_of(part, profile).value
    d = describe(part, node.local_body.shape, MATERIALS.get(name) if isinstance(name, str) else None)
    words = [ends.get(i, d["ends"][i]).replace("`", "") for i in (0, 1)]
    shaped = shape_text(d).rstrip("; ")
    out = [f"TUBE: {stock_text(d)}, cut {d['cut']:g} long (its longest generator {d['generator']:.1f} and an "
           f"allowance to dress the ends){'; ' + shaped if shaped else ''}", f"START: {words[0]}", f"END: {words[1]}"]
    if ends.get("vents"):
        out.append(f"VENTS: drilled into from {', '.join(ends['vents'])} on assembly")
    covered = {part.bore.path} if optional(part, "bore") is not None else set()
    copes = [f for f in (parent.part.features if parent is not None else ()) if isinstance(f, Cut) and
             f.target is part and f.tools and all(isinstance(t, TubeEnvelope) for t in f.tools)]
    if copes:
        out.append("COPES: print each template at 100% (check its 10mm square), wrap it round the tube with its 0deg "
                   "line on a line scribed along the tube's +x, trace and grind to the line")
        covered |= {f.path for f in copes}
    return out, covered


def write_welds(root, bom, tmp: Path, profile) -> tuple[list, str, list]:
    """`(files, welds.md text, gaps)`: nothing when `root` has no weld joint."""
    from aicad.kits.weld.kernel.tube_lints import describe, shape_text, stock_text

    ends, templates, schedule = cut_ends(root, bom)
    if not ends and not schedule:
        return [], "", []
    root_path = root.part.path

    def short(p) -> str:
        return p.path[len(root_path) + 1:] if p.path.startswith(root_path + ".") else p.path

    def row(p):
        return bom.row_of.get(p.path)

    files, gaps = [], []
    for rel, text in templates:
        path = tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        files.append(rel)
    tubes = [n for n in _walk(root) if has(n.part, "tube") and n.local_body is not None]
    lines = [f"# Welds of {root_path}", "",
             "The welded tubes' cut list, the cope templates and the weld schedule, read from the checked model "
             "(`aicad.kits.weld`). Each tube is cut from its stock: straight gauge, or a butted tube's profile "
             "(its butts at its ends: cut a butted tube from the end with the longer butt to spare). "
             "Templates are at 1:1: print at 100% and check the 10mm square.", "",
             "## Cut list", "",
             "| id | tube | stock | cut (mm) | start | end | mass (g) |", "|---|---|---|---|---|---|---|"]
    from aicad.process import MATERIALS, material_of

    buy: dict = {}
    for n in tubes:
        p = n.part
        name = material_of(p, profile).value
        d = describe(p, n.local_body.shape, MATERIALS.get(name) if isinstance(name, str) else None)
        e = ends.get(p, {})
        words = [e.get(i, d["ends"][i]) for i in (0, 1)]
        if e.get("vents"):
            words[0] += f"; vented into from {', '.join(e['vents'])}"
        r = row(p)
        mass = f"{d['mass']:.0f}" if d["mass"] is not None else ""
        shaped = shape_text(d).rstrip("; ")
        lines.append(f"| {r.id if r else ''} | `{short(p)}` | {stock_text(d)}{'; ' + shaped if shaped else ''} | "
                     f"{d['cut']:g} | {words[0]} | "
                     f"{words[1]} | {mass} |")
        key = stock_text(d)
        buy[key] = buy.get(key, 0.0) + d["cut"]
        if d["stock"] is None:
            gaps.append(FabGap(short(p), f"{short(p)}: Ø{d['od']:.4g} x {d['wall']:.3g}mm is not a listed tube size",
                            "name its stock (a bought shell, a machined bar) or pick a listed size"))
    lines += ["", "A tube's own +x is its 0deg line (`weld.tube` lays it toward `up`, the world's +z by default): "
              "scribe it along the tube before cutting; both ends' templates start on it. A bent tube is cut to its "
              "centreline's length and bent first, the scribed line carried round each bend with the tube "
              "(its end leg's 0deg line is that line where it reaches the end), then coped; an ovalised end is "
              "squashed before its cope is marked.", "",
              "## Weld schedule", "",
              "| joint | tube | kind | onto | weld (mm) | dihedral (deg) | leg (mm) | bead (g) | problem |",
              "|---|---|---|---|---|---|---|---|---|"]
    metal = 0.0
    for j, t, k, o, length, psi, leg, prob, bead in schedule:
        grams = _bead_grams(bead, profile)
        metal += grams or 0.0
        lines.append(f"| {j} | `{t}` | {k} | `{o}` | {length} | {psi} | {leg} | "
                     f"{'' if grams is None else f'{grams:.1f}'} | {prob} |")
    lines += ["", "Fillet welds (TIG on 4130), the leg the thinner wall where it is welded (a butted tube's butt), or "
              "the cope's leg=. A dihedral under 30deg is a narrow toe (Dowswell, AISC FRR 2016-03): a gas lens and "
              "a small cup. A cope's bead is modelled as a body (`weld.Bead`: the metal within g = leg/√2 of both "
              "tubes, outside both, a fillet's L²/2 of section at a square joint; more where the dihedral is far "
              "from 90deg) and counted in the mass" + (f": {metal:.1f}g of weld metal in all" if metal else "") +
              "; a slot's and a socket's are not. Not given: the tacking and welding order, and the distortion as "
              "it cools (align the frame after welding).", ""]
    lines += _bends_table(tubes, short, profile)
    lines += ["## Tube to buy", "", "| stock | total cut (mm) |", "|---|---|"]
    lines += [f"| {k} | {v:g} |" for k, v in buy.items()]
    lines.append("")
    return files, "\n".join(lines), gaps


def _bead_grams(bead, profile) -> float | None:
    """A bead's metal (g): its volume as built times its material's density; None for a weld with no bead."""
    from aicad.process import material_of

    if bead is None:
        return None
    node, vol = bead
    density = material_of(node.part, profile, strict=False).density  # the project's [materials] too, not only built-ins
    return None if density is None else vol * float(density.value) / 1000  # mm³ x g/cm³ -> g


def _bends_table(tubes, short, profile) -> list:
    """`welds.md`'s bends: each bend of every bent tube on its bender (`kernel.tube_lints.bends`): its angle and
    centreline radius, D of bend and wall factor, the tooling they want, and its springback: the angle to bend to
    and the die to set so it springs back to the model's."""
    from aicad.kits.weld import tube_rules as rules
    from aicad.kits.weld.kernel.tube_lints import bends

    rows = []
    for n in tubes:
        for i, b in enumerate(bends(n.part, profile)):
            s = b["spring"]
            spring = ("", "", "") if s is None else (f"{s['bend_to']:.1f}", f"{s['die']:.0f}",
                                                     f"{s['opens']:.1f}")
            rows.append(f"| `{short(n.part)}` | {i + 1} | {b['angle']:.1f} | {b['radius']:g} | {b['d']:.2g} | "
                        f"{b['wf']:.3g} | {b['tooling']} | {spring[2]} | {spring[0]} | {spring[1]} |")
    if not rows:
        return []
    return (["## Bends", "", "Each bend on a rotary-draw bender: its D of bend (centreline radius over OD) and "
             f"wall factor (OD over the wall there) pick the tooling ({rules.BEND_DIES.title.split(',')[0]}'s chart, "
             "a rule of thumb); its springback is a fully plastic section's elastic recovery "
             f"(σy·Zp / (E·I), {rules.SPRINGBACK.title}): on a die of the model's radius the bend opens by "
             "'opens'; bend it to 'bend to' on a die of 'die' and it springs back to the model's angle and radius. "
             "Bend a test piece first: the tube's ovalising and strain hardening are left out.", "",
             "| tube | bend | angle (deg) | radius (mm) | D of bend | wall factor | tooling | opens (deg) | "
             "bend to (deg) | die (mm) |", "|---|---|---|---|---|---|---|---|---|---|", *rows, ""])


def pack(root, bom, out: Path, profile) -> tuple:
    """The fab pack's share (the process registry's interface, `aicad.process.Process.pack`): `(the text of
    `welds.md`, None: none written; whether the pack's README lists it; gaps)`."""
    _, text, gaps = write_welds(root, bom, out, profile)
    return (text or None), bool(text), gaps
