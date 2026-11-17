"""The pure shaping of action replies, shared by the CLI (`aicad.cli`) and
the MCP server (`aicad.mcp_server`), so both say the same thing (spec §6):

- the text form of each action's output (`inspect_text`, `measure_text`,
  `query_text`, `catalog_text`, `export_text`, `drawing_text`, `test_text`, `error_text`,
  the short part tree `short_tree`, render legends), concise and with
  sources relative to the project root;
- `build_summary`, the `build` block every building action's structured
  reply carries next to its output (`{"ok", "errors", "warnings",
  "failed_checks"}`), and `build_status`, the one-line status the MCP text
  starts with when the build is not ok; `skills_lines`, the block the
  build's text ends with: the skills it points to and their Check items
  (M2d); `cards_lines`, the block after it: the cards the build follows
  and their conventions as Check items (M2e); `guides_line`, the line it
  ended with when it pointed to design guides (M2c, deprecated: no longer
  printed);
- the spec cards (M2e): `card_index_text` and `card_text`, the text of
  `aicad card [NAME]` and of `aicad://cards[/NAME]`, from the card as data
  (`aicad.cards.card_data`, also `--json`);
- `compare_files`, the lines naming what `compare` wrote;
- where files go: `part_path` names PNGs, `write_png` writes one,
  `test_dir` picks the project `aicad test` runs, `parse_section` reads
  `PLANE[:OFFSET]`.

Pure Python: it never imports OCP or the kernel (the meta-test checks)."""
import base64
import json
import os
import re
import textwrap
from pathlib import Path

from aicad.diagnostics import ERROR, WARNING, display_source, partial_text, range_text
from aicad.profile import find_root
from aicad.core.wording import count_text as _count

_SYMBOL = {"mm2": "mm²", "mm3": "mm³", "g/cm3": "g/cm³", "N*m": "N·m", "mm/s2": "mm/s²", "g*cm2": "g·cm²"}


def _num(value) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, float):
        return f"{value + 0.0:g}"  # + 0.0: -0.0 reads 0
    return str(value)


def _is_quantity(value) -> bool:
    return isinstance(value, dict) and set(value) == {"value", "unit"}


def fmt(value) -> str:
    """A structured value as text: a quantity `3mm`, a vector `(0, 0, 1)`, a
    dict `min (…)  max (…)`, None `-`."""
    if value is None:
        return "-"
    if _is_quantity(value):
        return f"{_num(value['value'])}{_SYMBOL.get(value['unit'], value['unit'])}"
    if isinstance(value, dict):
        return "  ".join(f"{k} {fmt(v)}" for k, v in value.items())
    if isinstance(value, (list, tuple)):
        return "(" + ", ".join(fmt(v) for v in value) + ")"
    return _num(value)


def _params(params: dict) -> str:
    return " ".join(f"{name}={fmt(value)}" for name, value in params.items())


def _short_own(node: dict, level: int, kinds, n: int | None) -> list[str]:
    """A part's line in the short tree: its path, params and port count, `[incomplete]` where its `build()` stopped;
    a collapsed pattern's prototype (`n` alike, M6c §2) ends `(xN)`."""
    cells = [node["path"]]
    if node["params"]:
        cells.append(_params(node["params"]))
    cells.append(_count(len(node["ports"]), "port"))
    if n:
        cells.append(f"(x{n})")
    if node.get("incomplete"):
        cells.append("[incomplete]")
    return ["  " * level + "  ".join(cells)]


def short_tree(node: dict) -> list[str]:
    """The short part tree `build` starts with: a line per part, its path,
    params and port count, `[incomplete]` where its `build()` stopped. Over
    `TREE_BUDGET` it pages as `inspect`'s tree does (M6c §2, `paged_tree`):
    patterns collapsed, then depth-limited, its last line saying so."""
    return paged_tree(node, _short_own, short=True)


# --- tree paging (M6c spec §2) ----------------------------------------------------------------------

# a reply's tree fits this many bytes (UTF-8), about 3,000 tokens at a conservative 3 bytes a token (no tokenizer
# is a dependency: spec Decision 1); a tree that fits prints in full, byte for byte as before M6c
TREE_BUDGET = 9000
# what an inspected part lists (`inspect --kinds`): its child parts, its features (an assembly's cuts, meetings
# and kit calls with them), its ports, and its params (with its kind and placement, process and material lines)
KINDS = ("part", "feature", "port", "param")
# the kinds a depth-limited tree keeps, most first: the params block (kind, placement, process, material) is the
# bulk of a leaf's lines, its features next; ports are its interfaces, kept longest
_SHED = (KINDS, ("part", "feature", "port"), ("part", "port"), ("part",))
_MARK = "\x03"  # brackets an inspectable path in a marker, so a collapsed range's substitution leaves it whole


def _fits(lines: list[str]) -> bool:
    return len("\n".join(lines).encode()) <= TREE_BUDGET


def leaf_count(node: dict) -> int:
    """The leaf parts below `node` (not `node` itself): what `(+N parts below)` and `tree: N parts` count, as the
    fixture's `parts 300` does (an assembly is counted by its leaves)."""
    return sum(leaf_count(c) if c["children"] else 1 for c in node["children"])


def _height(node: dict) -> int:
    """The levels of parts below `node` (0 for a leaf)."""
    return 1 + max(map(_height, node["children"])) if node["children"] else 0


def _instance_of(child: dict) -> tuple[str, int] | None:
    """`(pattern, index)` of a part-pattern instance whose path is `pattern[index]`, else None (a single part, or an
    instance exported under another name)."""
    pattern, index = child.get("pattern"), child.get("index")
    if pattern is None or not isinstance(index, int) or child["path"] != f"{pattern}[{index}]":
        return None
    return pattern, index


def _signature(child: dict, pattern: str, index: int) -> str:
    """What an instance must share with another to collapse with it (M6c §2: compare the text, not the model, so
    "differs only by placement" is exact): its whole `inspect` block, every level and kind, without its own kind
    line (which holds its index and placement), its index written `#`; and, for every part in it, what the text
    does not print but tells it apart (the Cuts that changed it, `cut_by`, and the specs it follows), so an
    instance a Cut changed prints on its own."""
    lines = _part_lines(child, None, own_kind=False)

    def unprinted(n: dict) -> list[str]:
        here = {k: n[k] for k in ("cut_by", "follows") if n.get(k)}
        return ([json.dumps(here, sort_keys=True, default=str)] if here else []) + [
            line for c in n["children"] for line in unprinted(c)]

    own, ours = f"{pattern}[{index}]", f"{pattern}[#]"
    return "\n".join(line.replace(own, ours) for line in lines + unprinted(child))


def alike_groups(children: list[dict]) -> list[list[dict]]:
    """`children` as groups in the order of each group's first member (a collapsed group prints at its first
    member's place, so the children keep their order but for the members it gathers): the instances of one part
    pattern whose `_signature`s are equal form one group (collapsed when it has two or more), every other child
    its own."""
    groups, by_key = [], {}
    for child in children:
        found = _instance_of(child)
        if found is None:
            groups.append([child])
            continue
        key = (found[0], _signature(child, *found))
        if key in by_key:
            by_key[key].append(child)
        else:
            by_key[key] = [child]
            groups.append(by_key[key])
    return groups


def _grouped(children: list[dict], state: dict) -> list[list[dict]]:
    """`alike_groups(children)`, once per list for a `page_tree` call (its passes lay the same tree out again)."""
    memo = state["memo"]
    if id(children) not in memo:
        memo[id(children)] = (children, alike_groups(children))  # the list held, so its id stays its own
    return memo[id(children)][1]


def _substitute(line: str, old: str, new: str) -> str:
    """`old` replaced by `new` in `line`, except within `_MARK`-bracketed paths (a marker's `inspect PATH` keeps the
    first instance's real path)."""
    cells = line.split(_MARK)
    return _MARK.join(cell.replace(old, new) if i % 2 == 0 else cell for i, cell in enumerate(cells))


def _layout(node: dict, own, *, state: dict | None, depth: int | None, kinds, level: int = 0, top=None,
            times: int = 1) -> list[str]:
    """`node`'s tree as `own(node, level, kinds, n)` writes each part (its lines, head first; `n` alike for a
    collapsed prototype), children below at `level + 1`; the node itself lists `top` (default `kinds`: the paging
    passes shed kinds from its descendants only). `state` (None: no collapsing; else `{"memo", "hit"}`, `hit` set
    when a group collapsed): a group of alike pattern instances (`alike_groups`) prints once, at its first
    member's place, its first member's block with its path written as the range (`screws[0-119]`). A part at
    `depth` (or every part, without `part` in `kinds`) keeps its children hidden and its head ends `(+N parts
    below: inspect PATH)` (`_marker`); `times` is how many parts a collapsed line stands for."""
    lines = own(node, level, top if top is not None else kinds, None)
    return lines + _children(node, own, state=state, depth=depth, kinds=kinds, level=level, head=lines, times=times)


def _marker(node: dict, kinds, level: int, times: int) -> str:
    """`  (+N parts below: inspect PATH)`: what a cut-off part hides (every instance's, on a collapsed range's
    line, `inspect` naming its first: `(+40 parts below: inspect m.carriages[0], one of 8)`) and the call that
    shows it: the inspected node's own is `--depth 1`; a part cut by `kinds` without `part`, those kinds and
    `part` (`--kinds part,port`)."""
    below = _count(leaf_count(node) * times, "part")
    calls = [] if level == 0 else [f"inspect {_MARK}{node['path']}{_MARK}"]
    if "part" not in kinds:
        calls.append("--kinds " + ",".join(k for k in KINDS if k == "part" or k in kinds))
    elif level == 0:
        calls.append("--depth 1")
    one_of = f", one of {times}" if times > 1 and level > 0 else ""
    return f"  (+{below} below: {' '.join(calls)}{one_of})"


def _children(node, own, *, state, depth, kinds, level, head, times=1) -> list[str]:
    children = node["children"]
    if not children:
        return []
    if "part" not in kinds or (depth is not None and level >= depth):
        head[0] += _marker(node, kinds, level, times)
        return []
    lines = []
    for group in (_grouped(children, state) if state is not None else [[c] for c in children]):
        first = group[0]
        if len(group) == 1:
            lines += _layout(first, own, state=state, depth=depth, kinds=kinds, level=level + 1, times=times)
            continue
        state["hit"] = True
        pattern, index = _instance_of(first)
        block = own(first, level + 1, kinds, len(group))
        block += _children(first, own, state=state, depth=depth, kinds=kinds, level=level + 1, head=block,
                           times=times * len(group))
        shown = f"{pattern}[{range_text(c['index'] for c in group)}]"
        lines += [_substitute(line, f"{pattern}[{index}]", shown) for line in block]
    return lines


def _tree_counts(node: dict) -> tuple[list[tuple[str, bool]], int, int]:
    """`(leaves, features, ports)` of `node`'s tree: each leaf part's `(class, in a pattern)`, and the features and
    ports of every part in it, the root's own with them."""
    leaves, features, ports = [], 0, 0

    def walk(n: dict, patterned: bool) -> None:
        nonlocal features, ports
        features += len(n["features"])
        ports += len(n["ports"])
        for c in n["children"]:
            inside = patterned or "pattern" in c
            if c["children"]:
                walk(c, inside)
            else:
                leaves.append((c["class"], inside))
                features += len(c["features"])
                ports += len(c["ports"])

    walk(node, "pattern" in node)  # an inspected instance: all it holds is in its pattern
    return leaves, features, ports


def tree_summary(node: dict) -> str:
    """`parts 300 (12 classes, 250 in patterns)  features 41  ports 12` (M6c §2): an assembly's leaf parts, their
    classes, those inside a part pattern (an instance's or an instance's descendants), and the features and ports
    of every part in the tree, the root's own with them."""
    leaves, features, ports = _tree_counts(node)
    classes = len({cls for cls, _ in leaves})
    return (f"parts {len(leaves)} ({classes} {'class' if classes == 1 else 'classes'}, "
            f"{sum(p for _, p in leaves)} in patterns)  features {features}  ports {ports}")


# the most bytes `class_counts` spends: a dozen classes fit, a tree of many more ends `+N more`
CLASSES_BUDGET = 600


def _class_tally(node: dict) -> dict[str, int]:
    """`{class: leaf parts of it}` in `node`'s tree, in the order each class is first met."""
    counts: dict[str, int] = {}
    for cls, _ in _tree_counts(node)[0]:
        counts[cls] = counts.get(cls, 0) + 1
    return counts


def class_counts(node: dict) -> str:
    """`classes: CapScrew x152, Washer x40, ...` (M6c §2, a paged tree's line before its trailer): how many leaf
    parts of each class the tree holds, most first (then by name), cut at `CLASSES_BUDGET` bytes with `+N more`
    for the classes left out, so a reader of a collapsed tree still sees each class's count."""
    counts = _class_tally(node)
    cells = [f"{cls} x{n}" for cls, n in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]
    line = "classes: " + ", ".join(cells)
    shown = len(cells)
    while len(line.encode()) > CLASSES_BUDGET and shown > 1:
        shown -= 1
        line = "classes: " + ", ".join(cells[:shown]) + f", +{len(cells) - shown} more"
    return line


def _trailer(node: dict, *, collapsed: bool, depth: int | None, height: int, kinds, short: bool) -> str:
    """The paged tree's last line (M6c §2): how it was cut (`patterns collapsed` only when a group collapsed) and
    the calls that page."""
    cells = [f"tree: {_count(leaf_count(node), 'part')}"]
    if collapsed:
        cells.append("patterns collapsed")
    if not short and tuple(kinds) != KINDS:
        cells.append("parts only" if tuple(kinds) == ("part",) else f"kinds {','.join(kinds)}")
    if depth is not None and depth < height:
        cells.append(f"depth {depth} of {height}")
    return (", ".join(cells) + f" ({TREE_BUDGET // 1000} KB budget): inspect PATH, --depth N, "
            f"--kinds {','.join(KINDS)}")


def page_tree(node: dict, own, *, depth: int | None = None, kinds=None, short: bool = False) -> dict:
    """The layout of `node`'s tree a reply prints (M6c §2), as `{"lines", "paged", "collapsed", "depth",
    "kinds"}`. A node with no parts below prints whole (as `kinds` asks): nothing to page. Otherwise the first that
    fits `TREE_BUDGET` of: (1) full, as before M6c; (2) patterns collapsed; (3) depth-limited, the deepest depth
    that fits, and at each depth (`inspect` only: the short tree has a line per part already) first with every
    kind, then shedding its descendants' kinds as `_SHED` does, down to their parts alone, a line each (the
    fixture's whole tree fits that way, where its depth 1 with every kind is 22 KB); else the node alone at depth
    0. The inspected node's own lines are always whole. A paged tree's last line says how (`_trailer`), the
    class counts (`class_counts`) before it; `inspect`'s has the summary line (`tree_summary`) before those. An explicit `depth` or `kinds` (`inspect
    --depth`, `--kinds`) is obeyed, its patterns collapsed when over budget; `kinds` naming every kind is the
    default."""
    if kinds is not None and set(kinds) >= set(KINDS):
        kinds = None
    every = tuple(k for k in KINDS if kinds is None or k in kinds)

    def layout(state, d, ks, top):
        lines = _layout(node, own, state=state, depth=d, kinds=ks, top=top)
        return [line.replace(_MARK, "") for line in lines]

    if not node["children"]:
        return {"lines": layout(None, None, every, None), "paged": False, "collapsed": False, "depth": None,
                "kinds": every}
    height = _height(node)
    memo = {}  # each children list's groups, once for every pass

    def paged(collapse, d, ks, top, explicit=False):
        state = {"memo": memo, "hit": False} if collapse else None
        lines = layout(state, d, ks, top)
        hit = bool(state and state["hit"])
        if not short and (explicit or collapse):
            lines.append(tree_summary(node))
        if collapse:
            lines.append(class_counts(node))
            lines.append(_trailer(node, collapsed=hit, depth=d, height=height, kinds=ks, short=short))
        return {"lines": lines, "paged": collapse, "collapsed": hit, "depth": d, "kinds": ks}

    if depth is not None or kinds is not None:
        out = paged(False, depth, every, None, explicit=True)
        return out if _fits(out["lines"]) else paged(True, depth, every, None, explicit=True)
    full = layout(None, None, KINDS, None)
    if _fits(full):
        return {"lines": full, "paged": False, "collapsed": False, "depth": None, "kinds": KINDS}
    sheds = (KINDS,) if short else _SHED
    for d in range(height, -1, -1):  # pass 2 is the first of these: every depth, every kind
        for ks in sheds:
            out = paged(True, None if d == height else d, ks, KINDS)
            if _fits(out["lines"]):
                return out
    return out  # nothing fits: the node alone, whole, its parts below counted


def paged_tree(node: dict, own, *, depth: int | None = None, kinds=None, short: bool = False) -> list[str]:
    """`page_tree`'s lines."""
    return page_tree(node, own, depth=depth, kinds=kinds, short=short)["lines"]


def annotate_tree(node: dict, root, *, depth: int | None = None, kinds=None) -> dict:
    """`node` as the JSON of an `inspect` whose text pages (M6c §2: the JSON is never cut): each part with
    children gains `"below"` (its leaf parts) and each instance of an alike group `"collapsed"` (the range it
    prints as, `machine_scale.screws[0-119]`), and the node itself `"classes"` (`{class: leaf parts}`, as the text's
    `classes:` line counts them, uncut); a tree whose text does not page, `node` as it was."""
    page = page_tree(node, _inspect_own(root), depth=depth, kinds=kinds)
    if not page["paged"]:
        return node

    def walk(n: dict) -> dict:
        out = {**n, "below": leaf_count(n)} if n["children"] else dict(n)
        children = []
        for group in alike_groups(n["children"]):
            if len(group) > 1:
                pattern = _instance_of(group[0])[0]
                shown = f"{pattern}[{range_text(c['index'] for c in group)}]"
                children += [(c, shown) for c in group]
            else:
                children.append((group[0], None))
        walked = {id(c): ({**walk(c), "collapsed": shown} if shown else walk(c)) for c, shown in children}
        out["children"] = [walked[id(c)] for c in n["children"]]
        return out

    return {**walk(node), "classes": _class_tally(node)}


def _port_line(port: dict, root) -> str:
    line = f"port {port['path']} -> {port['face']}"
    if port.get("via"):
        line += f" via {port['via']}"
    if port.get("hardware"):
        line += f" hardware {port['hardware']}"
    if port.get("load"):
        word = {"-z": " (down)", "+z": " (up)"}.get(direction_text(port["load"]), "")
        line += f"  load {direction_text(port['load'])}{word}"
    kind = port.get("kind", "face")
    if kind == "pattern":
        line += f"  pattern, {port.get('spacing') or _count(port.get('count', 0), 'hole')}"
    elif kind != "face":
        line += f"  {kind}"
    return f"{line}  {display_source(port.get('source'), root)}"


def _feature_line(feature: dict, root, word: str = "feature") -> str:
    kind = feature["type"] + (f" x{feature['count']}" if "count" in feature else "")
    drilled = feature.get("drilled")  # matched holes: `drilled under bay.tray.screws by bay` (the drill's line)
    by = f"  drilled under {', '.join(drilled['under'])} by {drilled['by']}" if drilled else ""
    return f"{word} {feature['path']} ({kind}){by}  {display_source(feature['source'], root)}"


def _paired(names: list[str]) -> list[str]:
    """`side[+u], side[-u]` written once as `side[±u]` (as
    `aicad.core.graph.role_listing` does)."""
    out, i = [], 0
    while i < len(names):
        head, bracket, key = names[i].partition("[+")
        if bracket and i + 1 < len(names) and names[i + 1] == f"{head}[-{key}":
            out.append(f"{head}[±{key}")
            i += 2
            continue
        out.append(names[i])
        i += 1
    return out


def _roles_text(feature: dict) -> str:
    """A feature's roles line: a Box's or Cylinder's names (its aliases)
    first, then, after `also`, its canonical ones; an operation's keyed
    sides paired (`side[±u]`)."""
    aliases = feature.get("aliases") or {}
    # as `aicad.core.graph.role_listing`: the declared names (a Box's aliases; an operation's `side`,
    # which names every side), then the rest
    declared = list(aliases) or list(dict.fromkeys(name.partition("[")[0] for name in feature["roles"]))
    also = [name for name in feature["roles"] if name not in declared]
    return (", ".join(declared) or "-") + (f"; also {', '.join(_paired(also))}" if also else "")


def _q_text(values: list) -> str:
    """`(600, 0, 0)mm` of a list of quantities of one unit."""
    unit = values[0]["unit"] if values else "mm"
    return "(" + ", ".join(_num(v["value"]) for v in values) + f"){unit}"


def _point_text(point: dict) -> str:
    """`xyz(x=6.2mm, y=-11.55mm) at (u, v) (6.2, -11.55)mm`: an xyz a feature took and where it resolved (L1;
    `actions._geometry` rounds the (u, v))."""
    given = ", ".join(f"{a}={float(v) + 0.0:.15g}mm" for a, v in zip("xyz", point["xyz"])  # as `str(xyz)` gives it
                      if v is not None)
    return f"xyz({given}) at (u, v) ({_num(point['uv'][0])}, {_num(point['uv'][1])})mm"


def _placement_text(placement: dict) -> str:
    """How a part was placed, as a short phrase (spec §4.3's record); paths
    are full, so they paste back into any tool."""
    by = placement["by"]
    if by == "origin":
        return "unplaced (on the owner's origin)"
    turn = "turn auto" if placement["turn"] is None else f"turn {fmt(placement['turn'])}"
    if by == "at":
        axis = placement.get("axis")  # G2b: `.at(..., axis=)`, a name or a list
        along = "" if axis is None else f" axis {axis if isinstance(axis, str) else tuple(axis)}"
        return f"placed at {_q_text(placement['at'])}{along} {turn}"
    if by == "on":
        text = f"placed on {placement['ref']}"
        if placement.get("point"):  # L1: an xyz, and below the offset it resolved to
            text += f" at {placement['point']}"
        if any(c["value"] for c in placement["offset"]):
            text += f" offset {_q_text(placement['offset'])}"
        if placement["lift"]["value"]:
            text += f" lift {fmt(placement['lift'])}"
        return text + (f" {turn}" if placement["turn"]["value"] else "")
    text = f"joint {placement['anchor']} <- {placement['moving']} {turn}"
    if any(c["value"] for c in placement["offset"]):
        text += f" offset {_q_text(placement['offset'])}"
    return text + (" flip" if placement.get("flip") else "")


def _kind_line(node: dict) -> str | None:
    """`kind part  placed at (600, 0, 0)mm turn 0deg` (a part-pattern
    instance also says which), or None for a tree without kinds."""
    if "kind" not in node:
        return None
    cells = [f"kind {node['kind']}"]
    if "pattern" in node:
        cells.append(f"instance {node['index']} of {node['pattern']}")
    if node.get("placement") is not None:
        cells.append(_placement_text(node["placement"]))
    return "  ".join(cells)


def _origin(resolved: dict) -> str:
    origin = resolved["from"]
    if origin == "own":
        return "(own)"
    return "(project default)" if origin == "project" else f"(inherited from {origin})"


def _made_line(node: dict) -> str | None:
    """`process fdm (own)  material pla 1.24g/cm³ (inherited from enclosure)`,
    or None for a tree without them."""
    process, material = node.get("process"), node.get("material")
    if process is None or material is None:
        return None
    name = material["value"]
    density = f" {fmt(material['density'])}" if material.get("density") is not None else ""
    return f"process {process['value']} {_origin(process)}  material {name}{density} {_origin(material)}"


def cut_text(cut: dict) -> str:
    """`c1  Cut(side, by=front)  removes 2000mm³`: a cut, its
    target and tools by their names in the assembly, and, once evaluated,
    the volume it removed (`fmt`: the tree's `mm3` reads `mm³`)."""
    by = cut["by"][0] if len(cut["by"]) == 1 else f"[{', '.join(cut['by'])}]"
    text = f"{cut['name']}  Cut({cut['target']}, by={by})"
    if cut.get("clearance", {}).get("value"):
        text = text[:-1] + f", clearance={fmt(cut['clearance'])})"
    if cut.get("removed") is not None:
        text += f"  removes {fmt({'value': round(cut['removed']['value'], 3) + 0.0, 'unit': 'mm3'})}"
    return text


def meeting_text(meeting: dict) -> str:
    """`m  meeting(front, left)  overlap 8100mm³`: a meeting,
    its parts by their names in the assembly, and, once evaluated, its kind
    and size (an overlap's volume, a contact's shared area)."""
    text = f"{meeting['name']}  meeting({meeting['a']}, {meeting['b']})"
    if meeting.get("kind") == "overlap":
        text += f"  overlap {fmt({'value': round(meeting['volume']['value'], 3) + 0.0, 'unit': 'mm3'})}"
    elif meeting.get("kind") == "contact":
        text += f"  contact {fmt({'value': round(meeting['area']['value'], 3) + 0.0, 'unit': 'mm2'})}"
    return text


def kit_call_text(call: dict) -> str:
    """`fl  wood.finger_joint(front, left)  reason: strong corner` (M2d
    a kit call with its parts and any argument it was given."""
    args = dict(call["args"])
    shown = [args.pop("a", "?"), args.pop("b", "?")]
    for name, value in args.items():
        if value is None or (isinstance(value, dict) and not value.get("value")):
            continue
        shown.append(f"{name}={fmt(value) if isinstance(value, dict) else value}")
    text = f"{call['name']}  {call['call']}({', '.join(shown)})"
    return text + (f"  reason: {call['reason']}" if call.get("reason") else "")


def _kit_lines(call: dict, root, pad: str) -> list[str]:
    """A kit call, then each node it made in core spelling, valid as code."""
    head = f"{pad}  {kit_call_text(call)}  {display_source(call['source'], root)}"
    return [head, *(f"{pad}    {line}" for line in call.get("code", ()))]


def _own_lines(node: dict, root, level: int, kinds=KINDS, n: int | None = None, own_kind: bool = True) -> list[str]:
    """A part's own lines in `inspect` (not its children's): its head, then by `kinds` (`KINDS`) its kind and
    placement, process and material, params and tool lines (`param`), ports (`port`), and features, meetings,
    cuts and kit calls (`feature`). A collapsed pattern's prototype (`n` alike, M6c §2) reads `(Class xN)` and
    its kind line `N instances of PATTERN` (their placements differ: inspect one); `own_kind` False leaves the
    kind line out (`_signature`)."""
    pad = "  " * level
    cls = node["class"] + (f" x{n}" if n else "")
    head = f"{pad}part {node['path']} ({cls})  {display_source(node['source'], root)}"
    lines = [head + ("  [incomplete]" if node.get("incomplete") else "")]
    lines += [f"{pad}  note: {note}" for note in node.get("drill_notes", ())]  # built alone, not drilled
    if "param" in kinds:
        kind = (f"kind {node['kind']}  {n} instances of {node['pattern']} (inspect one for its placement)" if n
                else _kind_line(node) if own_kind else None)
        if kind is not None:
            lines.append(f"{pad}  {kind}")
        made = _made_line(node)
        if made is not None:
            lines.append(f"{pad}  {made}")
        if node["params"]:
            lines.append(f"{pad}  params  {_params(node['params'])}")
        if node.get("kind") == "tool":
            lines.append(f"{pad}  {node['path'].rpartition('.')[2]}  tool  approach "
                         f"{direction_text(node['approach']) if node.get('approach') else 'none'}")
    if "port" in kinds:
        lines += [f"{pad}  {_port_line(p, root)}" for p in node["ports"]]
    if "feature" in kinds:
        lines += [f"{pad}  {_feature_line(f, root)}" for f in node["features"]]
        lines += [f"{pad}  {meeting_text(m)}" for m in node.get("meetings", ()) if m.get("kit") is None]
        lines += [f"{pad}  {cut_text(c)}" for c in node.get("cuts", ()) if c.get("kit") is None]
        for call in node.get("kit_calls", ()):
            lines += _kit_lines(call, root, pad)
    return lines


def _inspect_own(root):
    """`_layout`'s `own` for `inspect`: `_own_lines` with sources relative to `root`."""
    return lambda node, level, kinds, n: _own_lines(node, root, level, kinds, n)


def _part_lines(node: dict, root, depth: int = 0, own_kind: bool = True) -> list[str]:
    """A part's `inspect` block in full: its own lines, then each child's block, indented (no paging)."""
    lines = _own_lines(node, root, depth, own_kind=own_kind)
    for child in node["children"]:
        lines += _part_lines(child, root, depth + 1)
    return lines


_AXES = {0: "x", 1: "y", 2: "z"}


def direction_text(v) -> str:
    """A unit direction: a signed axis (`+z`, `-x`) when it is one, else a
    rounded vector `(0.707, 0, 0.707)`."""
    for i, c in enumerate(v):
        if abs(abs(c) - 1) <= 1e-6 and all(abs(o) <= 1e-6 for j, o in enumerate(v) if j != i):
            return ("+" if c > 0 else "-") + _AXES[i]
    return "(" + ", ".join(_num(round(c, 3) + 0.0) for c in v) + ")"


def _frame_text(frame: dict) -> str:
    origin = ", ".join(_num(c["value"]) for c in frame["origin"])
    unit = frame["origin"][0]["unit"] if frame["origin"] else "mm"
    axes = "  ".join(f"{k} {direction_text(frame[k])}" for k in ("n", "u", "v"))
    return f"frame  origin ({origin}){unit}  {axes}"


def _face_state(detail: dict) -> str | None:
    """How an inspected face ref (or a feature's role) stands: `n -z`,
    `curved`, `no face: <why>`, `2 faces  n +z`; None when unknown."""
    if "faces" not in detail:
        return None
    count = detail["faces"]
    if count == 0:
        note = detail.get("note", "")
        return "no face" + (f": {note.split(': ', 1)[1]}" if ": " in note else "")
    cells = [] if count == 1 else [_count(count, "face")]
    if detail.get("curved"):
        cells.append("curved")
    n = detail["frame"]["n"] if "frame" in detail else detail.get("n")
    if n is not None:
        cells.append(f"n {direction_text(n)}")
    return "  ".join(cells) or None


def _face_lines(node: dict) -> list[str]:
    """A feature's (or instance's) face lines: `face a.foot.top (end)  n
    -z`, the canonical name beside a Box's or Cylinder's alias; a draft's
    faces each on its own line below, with its direction."""
    aliases = node.get("aliases") or {}
    lines = []
    for face in node.get("faces", []):
        canonical = aliases.get(face["role"])
        name = face["path"] + (f" ({canonical})" if canonical and canonical != face["role"] else "")
        state = _face_state(face)
        lines.append(f"  face {name}" + (f"  {state}" if state else ""))
        lines += [f"    face {each['path']}" + (f"  n {direction_text(each['n'])}" if "n" in each else "")
                  for each in face.get("each", [])]
    return lines


# The tree keys of the arguments that shape a feature (`aicad.tree.feature_args`), in order.
_ARGS = ("taper", "axis", "offset", "angle", "sections", "ruled", "at", "neutral")


def _args_lines(feature: dict) -> list[str]:
    """`  args  axis=v angle=360deg`: the arguments the tree records for a
    feature (none: no line)."""
    args = {key: feature[key] for key in _ARGS if key in feature}
    return [f"  args  {_params(args)}"] if args else []


def inspect_text(out: dict, root) -> list[str]:
    if "results" in out:  # several paths (probe FINDINGS quick fix 13): each one's lines, an error as one line
        lines = []
        for item in out["results"]:
            if "error" in item:
                lines.append(f"{item['path']}: error: {item['error']['code']}: {item['error']['message']}")
            else:
                lines += inspect_text(item, root)
        return lines
    kind, node = out["kind"], out["node"]
    if kind == "part":  # M6c §2: paged over TREE_BUDGET, or as `depth`/`kinds` ask
        return paged_tree(node, _inspect_own(root), depth=out.get("depth"), kinds=out.get("kinds"))
    if kind == "pattern":
        first, last = node["instances"][0], node["instances"][-1]
        return [f"pattern {node['path']} ({node['class']} x{node['count']})  {display_source(node['source'], root)}",
                f"  part pattern of {_count(node['count'], 'instance')}, {first}…[{last.rpartition('[')[2]}"]
    if kind == "cut":
        text = cut_text(node).split("  ", 1)[1]
        return [f"cut {node['path']}  {text}  {display_source(node['source'], root)}"]
    if kind == "meeting":
        text = meeting_text(node).split("  ", 1)[1]
        kit = f"  (made by {node['kit']})" if node.get("kit") else ""
        return [f"meeting {node['path']}  {text}{kit}  {display_source(node['source'], root)}"]
    if kind == "kit":
        return [line.strip() if i == 0 else line[2:] for i, line in enumerate(_kit_lines(node, root, ""))]
    if kind == "feature" and node["type"] == "Datum":
        return [_feature_line(node, root)] + [f"  datum {d['path']}  {_frame_text(d['frame'])}"
                                              for d in node.get("frames", [])]
    if kind == "feature":
        cuts = [f"  cuts {node['cuts']}"] if node.get("cuts") else []
        drilled = node.get("drilled")
        cuts += [f"  drilled  {node.get('hole', 'holes')} from the {drilled['side']} side, by {drilled['by']}'s "
                 f"build() (drill())"] if drilled else []
        return [_feature_line(node, root), f"  roles  {_roles_text(node)}",
                *[f"  point {_point_text(p)}" for p in node.get("points", [])], *_args_lines(node), *cuts,
                *_face_lines(node)]
    if kind == "instance":
        count = node["count"]
        head = (f"instance {node['path']} ({node['type']}, {node['index']} of 0-{count - 1})  "
                f"{display_source(node['source'], root)}")
        return [head, *_face_lines(node)]
    if kind == "datum":
        return [f"datum {node['path']}" + (f"  {_frame_text(node['frame'])}" if "frame" in node else "")]
    if kind == "port":
        lines = [_port_line(node, root)]
        if "frame" in node:
            lines.append(f"  {_frame_text(node['frame'])}")
        if node.get("points"):
            lines.append("  points " + ", ".join(_q_text(p)[:-2] for p in node["points"]) + "mm")
        if node.get("note"):
            lines.append(f"  {node['note']}")
        return lines
    if "selects" in node:
        head = f"ref {node['path']} = {node['selects']}"
    elif "role" in node:
        head = f"ref {node['path']}  (role {node['role']} of {node['feature']})"
    else:
        head = f"ref {node['path']}"
    lines = [head]
    if "frame" in node:
        if node.get("faces", 1) > 1:
            lines.append(f"  {_count(node['faces'], 'face')}")
        lines.append(f"  {_frame_text(node['frame'])}")
    elif node.get("faces") == 0 or ("note" in node and "faces" not in node):
        lines.append(f"  {node['note']}")
    else:
        state = _face_state(node)
        if state:
            lines.append(f"  {state}")
    return lines


def measure_text(out: dict) -> list[str]:
    """`EXPR = value  at (x, y, z)  (note)`; for several expressions (`"results"`),
    a line each, an error as `EXPR: error: <code>: <message>`."""
    if "results" in out:
        lines = []
        for item in out["results"]:
            if "error" in item:
                error = item["error"]
                lines.append(f"{item['expr']}: error: {error['code']}: {error['message']}")
            else:
                lines += measure_text(item)
        return lines
    line = f"{out['expr']} = {fmt(out['value'])}"
    if out.get("location") is not None:
        line += f"  at {fmt(out['location'])}"
    if out.get("note"):  # L1: what a name was reduced to, where the nearest points lie
        line += f"  ({out['note']})"
    return [line]


_FACE_KEYS = ("type", "area", "center", "normal")


def query_text(out: dict) -> list[str]:
    faces = out["faces"]
    lines = [f"{out['selector']}: {_count(len(faces), 'face')}"]
    for face in faces:
        cells = [f"{face['part']} #{face['index']}"]
        cells += [face["type"]] if "type" in face else []
        cells += [f"{k} {fmt(face[k])}" for k in _FACE_KEYS[1:] if k in face]
        skip = {"part", "index", "tags", *_FACE_KEYS}
        cells += [f"{k} {fmt(v)}" for k, v in face.items() if k not in skip]
        cells.append(f"tags {', '.join(face.get('tags') or []) or '-'}")
        lines.append("  " + "  ".join(cells))
    if out.get("note"):
        lines.append(f"  {out['note']}")
    return lines


# How to declare a bolt or insert the catalog lacks: shown under any bolt or insert, and under no match.
CUSTOM_HARDWARE = [
    'your own: Bolt(name="M8", d=8*mm, head_d=13*mm, head_h=8*mm, nut_af=13*mm, nut_h=6.8*mm, '
    'clearances={"close": 8.4*mm, "normal": 9*mm, "loose": 10*mm})',
    '  (clearances optional for a catalog size: clearance() then uses the catalog bolt of the same d)',
    'your own: Insert(name="M5_HEATSET", bolt=M5, hole_d=6.4*mm, depth=9.5*mm)',
]
# How to declare a battery contact the catalog lacks: shown under any contact.
CUSTOM_CONTACT = [
    'your own: spring = Contact(name="MY_SPRING", maker="Acme", style="spring", cell="AA", spring_free=6*mm, '
    'spring_working=3*mm, width=8*mm, height=12*mm, source="Acme\'s drawing")',
    'your own: button = Contact(name="MY_BUTTON", maker="Acme", style="button", cell="AA", button_reach=0.6*mm, '
    'width=8*mm, height=11*mm, source="Acme\'s drawing")',
    '  (reaches from the contact\'s seat, the face it mounts on; the cells card sizes a bay from the pair: '
    'cells.holder("AA", 1, (spring, button)))',
]


# How to declare a wood screw the catalog lacks: shown under any wood screw.
CUSTOM_WOOD_SCREW = [
    'your own: MY_4MM = WoodScrew(name="MY_4MM", gauge=8, d=4*mm, root_d=2.6*mm, head="countersunk", head_d=8*mm, '
    'head_h=2.8*mm, head_angle=90*deg, pilot_softwood=2.5*mm, pilot_hardwood=3*mm, clearances={"normal": 4.5*mm}, '
    'source="the maker\'s drawing")',
    '  (clearances required, "normal" its shank hole; the wood_screws card checks its holes: '
    'wood_screws.screw(MY_4MM, 40*mm))',
]


# D1: how to declare each kind of bought-in part the catalog lacks, shown under any item of that kind.
CUSTOM_BY_KIND = {
    "bearing": ['your own: BallBearingSpec(name="6000", bore=10*mm, od=26*mm, width=8*mm, shaft_shoulder=12*mm, '
                'housing_shoulder=24*mm, source="the maker\'s drawing")  (from aicad.parts; plain lengths read as '
                'given; hole.bore(spec, shoulder=True) and BallBearing(spec=spec) take it)'],
    "motor": ['your own: Nema(spec=dataclasses.replace(parts.nema(17), length=38*mm, source="your motor\'s drawing"))'],
    "coupler": ['your own: Coupler(spec=CouplerSpec(name="MY_5X8", d1=5*mm, d2=8*mm, od=20*mm, length=26*mm, '
                'set_from_end=5*mm, source="the maker\'s drawing"))'],
    "lead_screw": ['your own: LeadScrew("Tr10x3", length=200*mm)  (any trapezoidal designation; "Tr8x8(P2)" for '
                   'four starts)'],
    "flange_nut": ['your own: FlangeNut(spec=FlangeNutSpec(name="MY_T8", thread_d=8*mm, flange_d=22*mm, '
                   'flange_t=3.5*mm, length=15*mm, body_d=10.2*mm, hole_d=3.5*mm, pcd=16*mm, source="..."))'],
    "rod": ['your own: Rod(spec=RodSpec(name="ROD6", d=6*mm, source="..."), length=150*mm)'],
    "linear_bearing": ['your own: LinearBearingSpec(name="LMK8UU", bore=8*mm, od=15*mm, length=24*mm, '
                       'groove_pitch=17.5*mm, groove_w=1.1*mm, groove_d=14.3*mm, source="the maker\'s drawing")'],
    "shaft_support": ['your own: ShaftSupport(spec=ShaftSupportSpec(name=..., shaft=..., axis_h=..., ...))'],
    "bearing_block": ['your own: BearingBlock(spec=BearingBlockSpec(name=..., shaft=..., axis_h=..., ...))'],
    "rail": ['your own: Rail(spec=RailSpec(name=..., width=..., height=..., ...), length=...)'],
    "carriage": ['your own: Carriage(spec=CarriageSpec(name=..., rail=..., height=..., ...))'],
    "ball_screw": ['your own: BallScrew(spec=BallScrewSpec(name="MY1204", d=12*mm, lead=4*mm, ball=2.5*mm, '
                   'pitch_d=12.25*mm, root=9.7*mm, ca=5800*N, c0a=11100*N, ca_alt=5800*N, c0a_alt=11100*N, '
                   'nut_k=255000*N/mm, play=0.05*mm, lead_error=0.05*mm, shaft_mass=870*g/m, nut="SFU1204", '
                   'fixed="BK10", floating="BF10", source="your screw\'s drawing"), length=400*mm)',
                   '  (ends for units aicad does not list: fixed_end=FixedEnd(...), floating_end=FloatingEnd(...) '
                   'from its drawing, a FixedEnd as floating_end for fixed-fixed; fixed=None or floating=None a plain '
                   'thread to that tip; a catalog size with other ends: BallScrew("SFU1204", length=400*mm, '
                   'fixed="FK10", floating="FF10"))'],
    "ball_nut": ['your own: BallNut(spec=BallNutSpec(name=..., screw_d=..., body_d=..., flange_d=..., hole_d=..., '
                 'screw=M4, ...))'],
    "end_support": ['your own: EndSupport(spec=EndSupportSpec(name="MY_BK", style="fixed", shape="block", bore=10*mm, '
                    'length=25*mm, width=60*mm, height=39*mm, hole_d=6.6*mm, cbore_d=10.8*mm, cbore_h=5*mm, '
                    'pitch=46*mm, mass=390*g, ca=6080*N, axial=3100*N, centre_h=22*mm, body_w=34*mm, ear_h=32.5*mm, '
                    'pitch_along=13*mm, screw=M6, source="your unit\'s drawing"))',
                    '  (a floating flange unit: EndSupport(spec=EndSupportSpec(name="MY_FF", style="supported", '
                    'shape="flange", bore=8*mm, length=12*mm, width=35*mm, height=43*mm, hole_d=3.4*mm, '
                    'cbore_d=6.5*mm, cbore_h=4*mm, pitch=35*mm, mass=70*g, ca=3350*N, c0=1400*N, flange_d=43*mm, '
                    'flange_t=7*mm, pilot=28*mm, screw=M3, source="your unit\'s drawing")); a block draws centre_h, '
                    'body_w, ear_h (pitch_along for four holes), a flange flange_d, flange_t, pilot)'],
    "pillow_block": ['your own: PillowBlock(spec=PillowBlockSpec(name=..., bore=..., length=..., ...))'],
    # (carry-over 3): R1's frame and head kinds
    "extrusion": ['your own: Extrusion(spec=dataclasses.replace(parts.HFS5_2040, name="MY_2040", mass_per_m=900*g/m, '
                  'source="your profile\'s maker"), length=400*mm)  (and its slot=, slot_depth=, tap=, its section\'s '
                  'area=, ix=, iy=, j= from its maker\'s table)'],
    "t-nut": ['your own: TNut(spec=TNutSpec(name="MY_NUT", slot=6*mm, screw=M5, width=5.6*mm, length=10*mm, '
              'height=5.8*mm, source="your nut\'s maker"))  (slot= its slot\'s opening: it joints only into a profile '
              'with that slot)'],
    "bracket": ['your own: Bracket(spec=BracketSpec(name="MY_BRACKET", slot=6*mm, screw=M5, leg=20*mm, width=20*mm, '
                'thickness=4*mm, hole_d=5.5*mm, holes=1, allowable=1000*N, source="your bracket\'s maker"))'],
    "spindle": ['your own: Spindle(spec=dataclasses.replace(parts.DC52_500W, name="MY_SPINDLE", mass=1600*g, '
                'source="your spindle\'s listing"), nose=45*mm)  (a ToolSpec(...): its clamp_d, body_l, nose_d, mass, '
                'power_in, power_out, rpm_min, rpm_max and collet, the name of the collet its nut takes)'],
    "collet": ['your own: EndMill("C3D_201", collet=ColletSpec("MY_ER11", range_min=0.5*mm, range_max=7*mm, '
               'nut_d=19*mm, nut_l=11.3*mm, length=18*mm))  (its nut_d and nut_l are its head\'s nut, here the '
               'ER11\'s, which the VFD65_1500W takes: a cutter joints into a head whose collet has that nut; the '
               'DC52_500W\'s ERM11 mini nut is 16 x 12mm; system="router" for a trim router\'s own)'],
    "end_mill": ['your own: EndMill(spec=EndMillSpec(name="MY_6MM", shank=6*mm, d=6*mm, flute_l=22*mm, oal=50*mm, '
                 'flutes=2), collet="ER11")'],
    "hex_key": ["your own: reach(..., room=<the key's arm>)"],
    "screwdriver": ["your own: reach(..., room=<the blade's length>)"],
    "pulley": ['your own: Pulley(spec=PulleySpec(name="GT2_24T_6", teeth=24, belt=6*mm, bore=8*mm, pd=15.28*mm, '
               'od=14.77*mm, face=7*mm, flange_d=19*mm, flange_t=1*mm, hub_d=18*mm, hub_l=7*mm, grub_z=3.5*mm, '
               'source="your pulley\'s drawing"))'],
    "idler": ['your own: Idler(spec=IdlerSpec(name="MY_IDLER", teeth=20, belt=6*mm, bore=5*mm, od=12.22*mm, '
              'face=7*mm, flange_d=18*mm, flange_t=1*mm, source="..."))  (a stack of bearings: mech.IdlerStack([...]))'],
    "belt": ["your own: mech.Belt([...], width=6*mm)  (GT2 6 and 9mm; another profile is not modelled)"],
    "servo": ['your own: Servo(spec=dataclasses.replace(parts.SG90, name="MY_SERVO", hole_pitch=28*mm, '
              'source="your servo\'s drawing"))'],
    "horn": ['your own: ServoHorn(spec=dataclasses.replace(parts.horn("single"), arm=15*mm))'],
    "foot": ['your own: Foot(spec=FootSpec(name="MY_FOOT", family="cylinder", d=15*mm, h=5*mm, source="..."))',
             '  (a recessed one for a screw: FootSpec(name="MY_FOOT", family="screw", d=12.7*mm, h=6.4*mm, '
             'cb_d=6.4*mm, cb_depth=4.7*mm, hole_d=3.2*mm, screw=M3, source="..."); screw= is what screw_fits and '
             'reach read)',
             '  (its maker\'s load window per foot, which feet_ok reads: FootSpec(..., load_min=2*kg, load_max=6*kg, '
             'source="..."); without them feet_ok cannot check its load)'],
    "drag_chain": ['your own: DragChain(spec=ChainSpec(name="MY_CHAIN", inner_h=15*mm, inner_w=20*mm, '
                   'outer_h=19.3*mm, outer_w=28.2*mm, r=38*mm, bend_h=95*mm, clearance=110*mm, pitch=20*mm, '
                   'source="..."), stroke=300*mm)',
                   '  (r to its pitch line; k= the length\'s add-on for its bend (default π·R + 2·pitch); on the '
                   'slide: mech.Slide(..., chains=[self.chain]), the whole chain re-solved as it moves, its bend at '
                   'half the travel; tray= the part its lower run rests on)'],
    "board": ['your own: Board(spec=BoardSpec(name="my_board", length=60*mm, width=55*mm, thickness=1.6*mm, '
              'hole_d=3.2*mm, screw=M3, parts_h=14*mm, holes=((3.5*mm, 3.5*mm), ...), source="your board\'s drawing"))'],
    # W1: a cable and a terminal of your own
    "cable": ['your own: CableSpec(name="MY_CABLE", od=6*mm, cores=4, k_moving=7.5, k_fixed=4, mm2=0.5*mm2, '
              'source="its datasheet"), then Cable(spec, ends=(a, b))  (flex_rated=False with no k for a cable with '
              'no datasheet: 10 x d, aicad\'s choice, and cables_ok warns it is unrated)'],
    "terminal": ['your own: Terminal(name="MY_PLUG", allowance=12*mm, rating=4.0, pins=4, source="its datasheet")  '
                 '(a port\'s hardware=: its allowance is the cable length it takes, rating amps per contact)'],
    # W2: a clip and a tie of your own
    "clip": ['your own: ClipSpec(name="MY_BASE", family="adhesive_base", footprint=(20*mm, 20*mm), height=4*mm, '
             'tie_max=4.8*mm, source="its datasheet"), then Clip(spec, on=self.<part>, face="+z", at=xyz(...), '
             'along="x")  (families: push, adhesive_base, screw_base, adhesive_clip, p_clip, edge, t_slot, tie_slot; '
             'aicad help clips)'],
    "tie": ['your own: TieSpec(name="MY_TIE", width=3.6*mm, thickness=1.2*mm, bundle=(1.5*mm, 35*mm), loop=180, '
            'source="its datasheet"), then Clip(..., tie=spec)'],
}


FIT_NAMES = {"close": "close/fine/H12", "normal": "normal/medium/free/H13", "loose": "loose/coarse/H14"}


def kinds_lines(kinds: list[dict]) -> list[str]:
    """`aicad catalog` alone (quick fix 8): a line per kind, its count, the query to try and its first names."""
    width = max(len(k["kind"]) for k in kinds)
    tries = max(len(k["try"]) for k in kinds)
    lines = [f"aicad catalog: {sum(k['count'] for k in kinds)} items of {len(kinds)} kinds; aicad catalog QUERY looks "
             "one up by a size, a name or a kind (M3, 608, drag chain)"]
    for k in kinds:
        names = ", ".join(k["names"]) + (", ..." if k["count"] > len(k["names"]) else "")
        lines.append(f"  {k['kind']:<{width}}  {k['count']:>3}  aicad catalog {k['try']:<{tries}}  {names}"[:196])
    lines.append("also: aicad card (the spec cards: VESA, NEMA, ...); a part aicad lacks is a Part of your own with "
                 "process = \"none\" (docs/guide/bought-parts.md)")
    return lines


def miss_lines(out: dict, carded: bool = False) -> list[str]:
    """Where a catalogue miss leads (quick fix 8): the part aicad has none of yet and how to write your own; the
    nearest kinds (each with its count and query) and names, then the own-part lines of those kinds (a bolt's or an
    insert's only when one is near); with nothing near (and no card), every kind."""
    lines = []
    yet = out.get("not_yet")
    if yet:
        lines += [f"not in the catalogue yet: {yet['what']}", yet["own"]]
    near = out.get("nearest") or {"kinds": [], "names": []}
    if near["names"]:
        lines.append(f"nearest names: {', '.join(near['names'])} (aicad catalog {near['names'][0]})")
    if near["kinds"]:
        lines.append("nearest kinds: " + ", ".join(f"{k['kind']} ({k['count']}: aicad catalog {k['try']})"
                                                   for k in near["kinds"]))
        found = [k["kind"] for k in near["kinds"]]
        if "bolt" in found or "insert" in found:
            lines += CUSTOM_HARDWARE
        for kind in found:
            lines += CUSTOM_BY_KIND.get(kind, [])
    if not yet and not near["names"] and not near["kinds"] and not carded:
        from aicad.catalog_kinds import kinds

        every = kinds()
        lines.append(f"nothing in the catalogue is near it; aicad catalog alone lists its {len(every)} kinds with a "
                     "query to try each:")
        lines += textwrap.wrap(", ".join(f"{k['kind']} ({k['count']})" for k in every), 116,
                               initial_indent="  ", subsequent_indent="  ")
    return lines


def catalog_text(out: dict) -> list[str]:
    """A line per item, then `cards: vesa (aicad card vesa)` when the query names a spec card. No query
    (quick fix 8): the kinds, each with its count, a query to try and its first names. No item: where to go
    (`miss_lines`), then the cards."""
    cards = ["cards: " + ", ".join(f"{c['name']} (aicad card {c['name']})" for c in out["cards"])] \
        if out.get("cards") else []
    if "entry" in out:
        return entry_lines(out["entry"])
    if "sources" in out and "kinds" not in out:
        return sources_lines(out["sources"])
    if out.get("query") is None and "kinds" in out:
        return kinds_lines(out["kinds"]) + (sources_lines(out["sources"])[:1] if out.get("sources") else [])
    parts = parts_lines(out.get("parts") or [])
    if not out["items"]:  # no row: where a miss leads, then the parts catalog's entries the query finds
        return [f"no catalog item matches {out['query']!r}", *miss_lines(out, bool(cards)), *parts, *cards]
    lines = []
    for item in out["items"]:
        bought = item.get("module") == "aicad.parts"  # D1: a bought-in part, with how to place it and its source
        # a bought part's reply keeps only its own keys (parts.data.REPLY_KEYS): `what`, `clearance` and the like are
        # its dimensions (a carriage's `clearance`), listed with the others; a bolt's are the hole sizes' lines
        own = ("kind", "name", "import", *(("module", "part", "values", "source") if bought else (
            "what", "hole_clearance", "hole_allowance", "clearance")))
        flat = {k: v for k, v in item.items() if k not in own and not (isinstance(v, dict) and not _is_quantity(v))}
        nested = {k: v for k, v in item.items() if k not in own and isinstance(v, dict) and not _is_quantity(v) and v}
        cells = [f"{item['kind']} {item['name']}" + (f" (from {item.get('module', 'aicad')} import {item['import']})"
                                                       if item.get("import") else "")
                 + (f" ({item['what']})" if item.get("what") and not bought else "")]
        if flat:
            cells.append(_params(flat))
        if item.get("hole_clearance") and not bought:  # M6a: hole.clearance's sizes first, each fit with its aliases
            sizes = " ".join(f"{FIT_NAMES.get(k, k)}={fmt(v)}" for k, v in item["hole_clearance"].items())
            cells.append(f"hole.clearance {sizes} (ISO 273, as drilled; on an FDM part hole.clearance adds [fits] "
                         f"hole {fmt(item['hole_allowance'])})")
        if item.get("clearance") and not bought:
            cells.append(f"{'clearance()' if item.get('hole_clearance') else 'clearance'} {_params(item['clearance'])}")
        cells += [f"{k} {_params(v)}" for k, v in nested.items()]
        if bought:
            cells.append(f"place it: {item['part']}")
            if item["values"] == "typical":
                cells.append("typical values: check your part")
            cells.append(f"source {item['source']}")
        lines.append("  ".join(cells))
    fits = out.get("fits")
    # said when it matters (friction 74): no project here, or a project whose [fits] are its own
    if fits and any(item["kind"] in ("bolt", "bearing", "wood_screw") for item in out["items"]) and (
            fits["from"] == "defaults" or fits.get("custom")):
        allowances = ", ".join(f"{k} {fmt(v)}" for k, v in fits.items() if k not in ("from", "custom"))
        where = "aicad's defaults (no project.toml here)" if fits["from"] == "defaults" else fits["from"]
        lines.append(f"hole sizes include the [fits] allowances of {where} ({allowances}); clearance() and fit() in "
                     "a part read its own project's: run aicad catalog in that project, or give --root")
    if any(item["kind"] in ("bolt", "insert") for item in out["items"]):
        lines += CUSTOM_HARDWARE
    if any(item["kind"] == "contact" for item in out["items"]):
        lines += CUSTOM_CONTACT
    if any(item["kind"] == "wood_screw" for item in out["items"]):
        lines += CUSTOM_WOOD_SCREW
    for kind in dict.fromkeys(i["kind"] for i in out["items"]):  # D1: the bought-in kinds' own-part lines
        lines += CUSTOM_BY_KIND.get(kind, [])
    return lines + parts + cards


PARTS_SHOWN = 12  # the parts catalog's entries a catalog reply lists; --json has them all


def _entry_head(e: dict) -> str:
    where = "your project" if e["origin"] == "local" else e["source"]
    version = f" {e['version']}" if e.get("version") else ""
    return f"{e['kind']} {e['name']}{version} ({e['origin']}: {where})"


def parts_lines(parts: list[dict]) -> list[str]:
    """The parts catalog's entries a query finds (`aicad.library`): a line each, its kind, name, origin, summary and
    the line that uses it; the first `PARTS_SHOWN`, then how many more."""
    if not parts:
        return []
    lines = [f"parts catalog: {len(parts)} entr{'y' if len(parts) == 1 else 'ies'} (aicad catalog --show NAME for "
             "one's params)"]
    for e in parts[:PARTS_SHOWN]:
        summary = f"  {e['summary']}" if e.get("summary") else ""
        lines.append(f"  {_entry_head(e)}{summary}  use: {e['use']}"[:196])
    if len(parts) > PARTS_SHOWN:
        lines.append(f"  ... {len(parts) - PARTS_SHOWN} more (--json lists them all)")
    return lines


def entry_lines(e: dict) -> list[str]:
    """`aicad catalog --show NAME`: one entry, its summary, params with their defaults, file and the line that uses
    it."""
    lines = [_entry_head(e), f"  id: {e['id']}"]
    if e.get("summary"):
        lines.append(f"  {e['summary']}")
    if e.get("params"):
        lines.append("  params: " + ", ".join(f"{n}={v}" for n, v in e["params"]))
    if e.get("file"):
        lines.append(f"  file: {e['file']}")
    lines.append(f"  use: {e['use']}")
    if e["kind"] in ("part", "assembly"):
        lines.append(f"  or: library.get({e['id']!r}) (from aicad import library)")
    return lines


def sources_lines(sources: list[dict]) -> list[str]:
    """`aicad catalog --sources`: the parts catalog's sources, each with its origin and count."""
    total = sum(s["count"] for s in sources)
    lines = [f"parts catalog: {total} entries from {len(sources)} sources: "
             + ", ".join(f"{s['name']} {s['count']}" for s in sources)
             + " (aicad catalog --sources; --origin builtin|local narrows a query)"]
    width = max(len(s["name"]) for s in sources)
    lines += [f"  {s['name']:<{width}}  {s['origin']:<7}  {s['count']:>4}  {s['summary']}" for s in sources]
    return lines


# --- spec cards --------------------------------------------------------------------------


def card_index_text() -> str:
    """The cards' index (`aicad card`, `aicad://cards`): a line per card, its name, title and keywords, sorted by
    name, then a line per card module that does not import, `<name>  broken: aicad.cards.<name> does not load
    (<why>)`, so the others still serve; no trailing newline."""
    from aicad.cards import broken_modules, card_index

    cards, broken = card_index(), broken_modules()
    lines = ["aicad cards: aicad card NAME prints one (MCP: aicad://cards/NAME)", ""]
    lines += [f"{c.name}  {c.title}  keywords: {', '.join(c.keywords)}" for c in cards]
    lines += [f"{name}  broken: aicad.cards.{name} does not load ({why})" for name, why in broken.items()]
    return "\n".join(lines if cards or broken else [*lines, "no cards yet"])


def _value_text(value: dict) -> str:
    text = f"{value['name']} = {fmt(value['value'])}"
    if value["tolerance"]:
        text += f" (tolerance {' to '.join(fmt(t) for t in value['tolerance'])})"
    if value["typical"]:
        text += " typical"
    return f"{text}  ({value['source']})"


def card_text(card) -> str:
    """A card (`aicad card NAME`, `aicad://cards/NAME`): its title, summary, keywords and module, then each spec
    constructor's signature, how to follow it, its helpers (each method's signature and its docstring's first
    sentence, each attribute's type: M2e card gaps A1), its examples' values with their sources, its roles, rules and
    conventions; no trailing newline. Built from `aicad.cards.card_data`; a `CardError` as it."""
    from aicad.cards import card_data

    data = card_data(card)
    short = data["module"].rpartition(".")[2]
    lines = [f"{data['name']}: {data['title']}", data["summary"], f"keywords: {', '.join(data['keywords'])}",
             f"module: {data['module']} (from aicad.cards import {short})"]
    for spec in data["specs"]:
        lines += ["", f"spec {spec['signature']}"]
        lines += [f"  {spec['doc']}"] if spec["doc"] else []
        lines.append(f"  follow: {spec['follow']}")
        if spec["helpers"]:
            lines.append("  helpers:")
            lines += [f"    {h['signature']}" + (f"  {h['doc']}" if h["doc"] else "") for h in spec["helpers"]]
        for example in spec["examples"]:
            lines.append(f"  example {example['spec']}")
            lines += [f"    {_value_text(v)}" for v in example["values"]]
        if spec["roles"]:
            lines.append("  roles:")
            lines += [f"    {r['name']}  {r['kind']}  {r['doc']}" + (" (optional)" if r["optional"] else "")
                      for r in spec["roles"]]
        if spec["rules"]:
            lines.append("  rules:")
            lines += [f"    {r['id']}: {r['text']}  ({r['source']})" for r in spec["rules"]]
        if spec["conventions"]:
            lines.append("  conventions:")
            lines += [f"    {c['id']}: {c['text']}  ({c['source']})" for c in spec["conventions"]]
    return "\n".join(lines)


def animation_text(shown: dict, path) -> str:
    """An animation's line: `iso  800x600  46 frames (fold 0 to 86.6deg; camera orbit)  <path>`."""
    said = [", ".join(f"{m['motion']} {m['low']:g} to {m['high']:g}{m['unit']}" for m in shown["motions"])]
    if shown.get("camera"):
        said.append(f"camera {shown['camera']}")
    return (f"{shown['view']}  {shown['width']}x{shown['height']}  {shown['frames']} frames "
            f"({'; '.join(s for s in said if s)})  {path}")


def legend_text(legend: list[str], steps: bool = False) -> list[str]:
    """A view's legend, indented: its numbered markers, then how many
    labelled faces are not visible in this view (`--json` lists them); an
    exploded view's steps (X1 `--steps`) every line, the steps not visible
    in it too (a build's steps are few, and each is one to fit)."""
    if steps:
        return [f"  {entry}" for entry in legend]
    hidden = [entry for entry in legend if entry.startswith("\u2013 ")]
    lines = [f"  {entry}" for entry in legend if entry not in hidden]
    if hidden:
        lines.append(f"  (+{_count(len(hidden), 'labelled face')} not visible in this view)")
    return lines


def _drawings_count(c: dict) -> str:
    """`3 drawings`, `+ the assembly (2 sheets)` when the pack drew it (M9c)."""
    sheets = c.get("assembly_sheets")
    return _count(c["drawings"], "drawing") + (f" + the assembly ({_count(sheets, 'sheet')})" if sheets else "")


def _fab_text(out: dict) -> list[str]:
    """`--format fab`'s reply (F1): the pack's directory and counts on one line, its files, then each gap."""
    c = out["counts"]
    steps = c["steps"]
    lines = [f"fab/: {len(out['files'])} files (bom: {c['made']} made, {c['bought']} bought, {c['fastener']} "
             f"fasteners, {c['stock']} by length; holes: {c['holes']} on {_count(c['plates'], 'plate')}; build order: "
             f"{_count(steps, 'step')} verified; " + (_drawings_count(c) + "; " if "drawings" in c else "")
             + f"{_count(len(out['gaps']), 'gap')}) in {out['dir']}"]
    lines += [f"  gap: {g['where']}: {g['what']}" for g in out["gaps"][:10]]
    if len(out["gaps"]) > 10:
        lines.append(f"  (+{len(out['gaps']) - 10} more in GAPS.md)")
    notes = [f"  drawing {d['id']}: {n}" for d in out.get("drawing_notes", ()) for n in d["notes"]]  # M9
    lines += notes[:10]
    if len(notes) > 10:
        lines.append(f"  (+{len(notes) - 10} more drawing notes in README.md)")
    return lines


def export_text(out: dict) -> list[str]:
    if out.get("format") == "fab":  # F1
        lines = _fab_text(out)
    elif out.get("each"):  # M6a: a line per part, with its count and triangles
        lines = [f"wrote {f['path']}  {f['bytes']} bytes  {f['part']}" + (f" ×{f['count']}" if f["count"] > 1 else "")
                 + (f"  {f['triangles']} triangles" if "triangles" in f else "")
                 + ("  machined (cnc): its STEP, as modelled in its own axes" if f.get("process") == "cnc" else "")
                 for f in out["files"]]
        lines += [f"skipped: {s['part']} (process {s['process']}: {s['why']})" for s in out.get("skipped", [])]
    else:  # a structured STEP (M6c) states its products and part instances; any other file its bytes
        lines = [f"wrote {f['path']}: {_count(f['products'], 'product')}, {_count(f['instances'], 'instance')}, "
                 f"{f['bytes'] / 1000:,.0f} KB" if "products" in f else f"wrote {f['path']}  {f['bytes']} bytes"
                 for f in out["files"]]
    notes = []
    if "triangles" in out:
        notes.append(_count(out["triangles"], "triangle"))
    if out.get("warnings"):
        notes.append(_count(out["warnings"], "warning"))
    if out.get("failed_checks"):
        notes.append("failed checks: " + ", ".join(out["failed_checks"]))
    if out.get("note"):
        notes.append(out["note"])
    if notes:
        lines.append(", ".join(notes))
    if out.get("wireviz"):  # W1: --format cables, whether wireviz drew the harness
        lines.append(out["wireviz"]["message"])
    return lines


def drawing_text(out: dict) -> list[str]:
    """M9: a line per drawing (`P01 plate  A4 1:2  <svg path>`), then each other file it wrote, each stale one it
    removed (`removed: <path> (a format not written now)`), its notes and its findings (`info:
    undimensioned-feature: ...`, M9b), one a line."""
    lines = []
    for d in out["drawings"]:
        files = d["files"]
        lines.append(f"{d['id']} {d['designation']}  {d['sheet']} {d['scale']}  " + (files[0] if files else ""))
        lines += [f"  {f}" for f in files[1:]]
        lines += [f"  removed: {f} (a format not written now)" for f in d.get("removed", ())]
        lines += [f"  note: {n}" for n in d["notes"]]
        lines += [f"  {f['level']}: {f['code']}: {f['message']}" for f in d.get("diagnostics", ())]
    return lines


def error_text(error: dict, text: str | None = None) -> list[str]:
    """`error: <code>: <message>`, and a caret under `text` at the error's
    1-based `column` when it has one, labelled with the code and what was
    not understood (the message up to its first `: ` or `;`), so the caret
    line read alone still says what is wrong."""
    lines = [f"error: {error['code']}: {error['message']}"]
    column = error.get("column")
    if text is not None and isinstance(column, int) and column >= 1:
        head = re.split(r": |; ", error["message"], maxsplit=1)[0]
        lines += [f"  {text}", "  " + " " * (column - 1) + f"^ {error['code']}: {head}"]
    return lines


def test_text(out: dict, checks: bool = False) -> list[str]:
    """A line per file (`parts/a.py  ok — 2 checks passed`, the rows of a failed one indented under it, every
    file's rows with `checks`, `skipped (no part)` for a helper module), in name order, then the total. A partial
    test (`--only`, `--skip`) labels a file that passed what ran `partial`, and its total says it is not a pass of
    the project: `partial — 4 of 160 checks run (--only cables_ok) in 2 parts, all passed: not a pass of the
    project (...)`."""
    root = out["root"]
    entries = [(e["target"], e) for e in out["parts"]] + [(t, None) for t in out["skipped"]]
    lines = []
    for target, entry in sorted(entries, key=lambda pair: pair[0]):
        if entry is None:
            lines.append(f"{target}  skipped (no part)")
            continue
        status, *rows = entry["text"].splitlines()  # L1: the counts line is the first
        counts = status.partition(" — ")[2]
        findings = entry.get("determinism")
        if findings is not None:
            counts += f", {_count(len(findings), 'determinism finding')}" if findings else ", deterministic"
        partial = not entry["ok"] and _passed_partial(entry)
        lines.append(f"{target}  {'ok' if entry['ok'] else 'partial' if partial else 'FAILED'} — {counts}")
        if not (entry["ok"] or partial) or checks:
            lines += [f"  {row}" for row in rows]
        if not entry["ok"]:
            lines += [f"  {display_source(d['source'], root)}  {d['path']}  {d['level']}  {d['code']}  "
                      f"{d['message']}" for d in findings or []]
    parts = len(out["parts"])
    failed = sum(not (e["ok"] or _passed_partial(e)) for e in out["parts"])
    skipped = f", {len(out['skipped'])} skipped" if out["skipped"] else ""
    partial = out.get("partial")
    if failed:
        lines.append(f"FAILED — {failed} of {parts} parts failed{skipped}"
                     + (f", {partial_text(partial)}" if partial else ""))
    elif partial:
        lines.append(f"partial — {partial_text(partial)} in {_count(parts, 'part')}, all passed{skipped}: not a pass "
                     "of the project (aicad test without --only and --skip runs every check)")
    else:
        lines.append(f"ok — {_count(parts, 'part')} passed{skipped}")
    return lines


def _passed_partial(entry: dict) -> bool:
    """Whether a test entry is a partial build that passed what ran, with no determinism finding."""
    return bool((entry["result"].get("partial") or {}).get("passed") and not entry.get("determinism"))

test_text.__test__ = False  # not a pytest test


# --- the build block ----------------------------------------------------------------------------------


def build_summary(result: dict) -> dict:
    """`{"ok", "errors", "warnings", "failed_checks"}` from
    `BuildResult.to_dict()`: the counts the text form's status line shows
    (allowed diagnostics are not counted), and `"checked": false` when the
    checks did not run (`inspect`, `measure`, `query` and `render` by default), so its `ok`
    never reads as the checks passing; a partial build's `"partial"` (`--only`, `--skip`: `{"only",
    "skip", "run", "of", "passed"}`, its `ok` false)."""
    counted = [d for d in result["diagnostics"] if d.get("suppressed_reason") is None]
    out = {
        "ok": bool(result["ok"]),
        "errors": sum(d["level"] == ERROR for d in counted),
        "warnings": sum(d["level"] == WARNING for d in counted),
        "failed_checks": sum(c["status"] != "pass" for c in result["checks"]),
    }
    if result.get("checked") is False:
        out["checked"] = False
    if result.get("partial") is not None:  # --only, --skip: `ok` false, `partial.passed` whether what ran passed
        out["partial"] = dict(result["partial"])
    return out


def build_status(build_text: str) -> str:
    """`build FAILED — 1 error (bad-override), 0 checks passed`: the status line (the first
    line) of a build's text form, labelled."""
    lines = build_text.splitlines()
    return f"build {lines[0]}" if lines else "build FAILED"


def guides_line(guides: list[str]) -> str | None:
    """`guides: aicad://guides/a, aicad://guides/b`, or None when no guide
    matches: the last line of `build`'s text in M2c. Deprecated (M2d): the
    skills block (`skills_lines`) replaced it, and nothing prints it."""
    return "guides: " + ", ".join(guides) if guides else None


def skills_lines(skills: list[dict]) -> list[str]:
    """The block that ends `build`'s text (the CLI's and MCP's), after the
    text form's rows, from a build reply's `"skills"`: a line naming the skills
    and how to read one, then each skill's Check items under a line saying
    why it applies; `[]` when no skill matches.

        skills: alpha, gamma (aicad skill NAME, aicad://skills/NAME)
        check alpha (process fdm):
          [ ] wall: Every printed wall is at least 1.2mm thick.
        check gamma (load on rest.seat; lint port-obstructed):
          [ ] load-path: Each load runs to a fixing."""
    if not skills:
        return []
    lines = [f"skills: {', '.join(s['name'] for s in skills)} (aicad skill NAME, aicad://skills/NAME)"]
    for s in skills:
        lines.append(f"check {s['name']} ({'; '.join(s['why'])}):")
        lines += [f"  [ ] {c['id']}: {c['text']}" for c in s["checks"]]
    return lines


CARD_WHYS = 4  # a card followed on more parts than this is summarised by spec
CARD_NAMED = 2  # the parts named per spec in the summary


def _card_why(card: dict) -> str:
    """Why the block lists `card`: each part that follows it, or, on more than `CARD_WHYS` parts (and an `"on"`
    entry), each spec with how many parts follow it and the first `CARD_NAMED` of them."""
    on = card.get("on")
    if not on or len(card["why"]) <= CARD_WHYS:
        return "; ".join(card["why"])
    out = []
    for spec, paths in on.items():
        if len(paths) == 1:
            out.append(f"{spec} on {paths[0]}")
            continue
        more = len(paths) - CARD_NAMED
        named = ", ".join(paths[:CARD_NAMED]) + (f" and {more} more" if more > 0 else "")
        out.append(f"{spec} on {len(paths)} parts: {named}")
    return "; ".join(out)


def cards_lines(cards: list[dict]) -> list[str]:
    """The block after the skills block, from a build reply's `"cards"`: a line naming the cards the
    build follows and how to read one, then each card's conventions as Check items, with their sources, under a line
    naming its specs and why; `[]` when the build follows none.

        cards: vesa (aicad card NAME, aicad://cards/NAME)
        check vesa MIS-D 100 (follows on bracket):
          [ ] pad-only: The bracket touches the display only on the pad. (VESA FDMI, the mounting pad)

    A card followed on more than `CARD_WHYS` parts is summarised by spec (the shed's 64 timber members):
    `check timber (timber 47 x 100mm C16 on 21 parts: shed.bearer_0, shed.bearer_1 and 19 more; ...)`."""
    if not cards:
        return []
    lines = [f"cards: {', '.join(c['name'] for c in cards)} (aicad card NAME, aicad://cards/NAME)"]
    for c in cards:
        summarised = c.get("on") and len(c["why"]) > CARD_WHYS
        lines.append(f"check {c['name'] if summarised else ', '.join(c['specs'])} ({_card_why(c)}):")
        lines += [f"  [ ] {item['id']}: {item['text']} ({item['source']})" for item in c["checks"]]
    return lines


# --- files --------------------------------------------------------------------------------------------


def compare_files(out: dict) -> list[str]:
    """The files `compare` wrote, after its sheet's text: the
    sheet and the markdown beside it."""
    sheet = Path(out["sheet"])
    return [f"wrote {sheet}", f"wrote {sheet.with_name('compare.md')}"]


def part_path(tree: dict | None, part: str | None) -> str:
    """The full dotted path of `part` (full, or relative to the root part;
    None for the root): what render PNGs are named after."""
    root_path = tree["path"] if tree else "part"
    if not part or part == root_path or part.startswith(root_path + "."):
        return part or root_path
    return f"{root_path}.{part}"


def write_png(data: str, path: Path) -> str | None:
    """Write a base64 PNG to `path`: None, or why it could not be written."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(base64.b64decode(data))
    except OSError as err:
        return f"cannot write {path}: {err.strerror or err}"
    return None


def test_dir(directory: str | os.PathLike | None) -> Path:
    """The project `aicad test` runs: DIR itself when it holds `parts/`,
    else its project root (DIR defaults to the working directory). A DIR
    that does not exist, or is not a directory, is returned unchanged (not
    walked up from with `find_root`) so `run_tests` names it in a
    `bad-target` error instead of silently testing an enclosing project."""
    if directory is None:
        start = Path(os.getcwd()).resolve()
    else:
        start = Path(directory).resolve()
        if not start.is_dir():
            return start
    return start if (start / "parts").is_dir() else find_root(start)


test_dir.__test__ = False  # not a pytest test


def parse_section(text: str) -> dict | None:
    """`"xz"` or `"xz:1.5"` / `"xz:1.5mm"` -> `{"plane", "offset"}` (mm); None
    when the offset is malformed (`section_error(text)` says so)."""
    plane, _, offset = text.partition(":")
    offset = offset.strip().removesuffix("mm").strip()
    try:
        value = float(offset) if offset else 0.0
    except ValueError:
        return None
    return {"plane": plane.strip(), "offset": value}


def animation_file(name: str, view: str, fmt: str = "gif", camera: str | None = None) -> str:
    """The file an animation writes: `<name>-animate-<view>.<fmt>`; along a camera path `<name>-animate-<v1>-<v2>...`,
    an orbit `<name>-animate-<view>-orbit...`."""
    if camera and camera != "orbit":
        view = camera.replace(",", "-")
    elif camera == "orbit":
        view = f"{view}-orbit"
    return f"{name}-animate-{view}.{fmt}"


def render_file(name: str, view: str, section: dict | None, print_pose: bool = False, explode: bool = False,
                field: str | None = None) -> str:
    """The file a render writes: `<name>-<view>.png`, or for a section
    `<name>-<view>-section-<plane>[-<offset>mm][-flip].png`, so a section
    never overwrites the plain view (friction 22). A negative
    offset is written with an `m`, `-m5mm`, not `--5mm` (fix round 1). A
    part in its print pose (L1 `render --print`) is `<name>-print-<view>...`,
    an exploded view (X1 `render --explode`) `<name>-explode-<view>.png`, a field's (`render --field stress`)
    `<name>-stress-<view>...`."""
    if field:
        name = f"{name}-{field}"
    if print_pose:
        name = f"{name}-print"
    if explode:
        name = f"{name}-explode"
    if not section:
        return f"{name}-{view}.png"
    offset = float(section.get("offset", 0.0) or 0.0)
    shown = f"m{-offset:g}" if offset < 0 else f"{offset:g}"
    return (f"{name}-{view}-section-{section['plane']}" + (f"-{shown}mm" if offset else "")
            + ("-flip" if section.get("flip") else "") + ".png")


def not_exploded_text(out: dict) -> list[str]:
    """X1: after an exploded render's paths, each child it left in place (`not exploded: <path> (<why>)`), once
    for every view, each pair it draws overlapping that did not as built (`overlaps in the exploded view: <a> /
    <b>`; `overlap not checked: <a> / <b>` where OCCT could not tell), and each build order that failed, its
    message's first line."""
    lines = [f"not exploded: {row['path']} ({row['why']})" for row in out.get("not_exploded", ())]
    lines += [f"overlaps in the exploded view: {row['a']} / {row['b']}" for row in out.get("overlaps", ())]
    lines += [f"overlap not checked: {row['a']} / {row['b']}" for row in out.get("overlaps_unchecked", ())]
    for row in out.get("build_orders_failed", ()):
        first = (row["message"] or "").splitlines()[0] if row.get("message") else ""
        lines.append(f"build order failed: {row['path']}: {first}")
    return lines


def section_error(text: str) -> str:
    return f"expected PLANE[:OFFSET] (e.g. xz or xz:5mm), got {text!r}"
