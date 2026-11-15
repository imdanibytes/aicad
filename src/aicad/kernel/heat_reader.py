"""The analysis backbone of an evaluated subtree (analysis layer spec §2.1, steps P2-P3): its parts and cables as
entities, and what the electrics and thermal plugins read, each a lazy attribute (`Backbone` providers):

- `leaf`: the leaf parts (no children, not a tool), each `(True, "")`.
- `cable_current`: each cable's `(amps or None, its rule or why none)`, as `cables_ok` reads it (`cable_current`).
- `cable_resistance`: each cable's `(Ω or None, how or why none)`: `cables.rules.loop_resistance` at 20°C over its
  length (the length it comes in, else its drawn length as built: its cut length, `cables_ok`'s, adds its slack and
  its ends).
- `losses`: each part on a power circuit as a load, `((η, output W) or None, origin or why)`: a pass-through with
  an efficiency (its `Power.into(efficiency=)`, or a supply's catalogue `efficiency`) by its feeds' draw; a load with
  no loss figure None, its why naming the `thermal.source` line that states it.
- `stated_heat`: each part's `thermal.source` records summed, `(W, their lines)`: read from every part's checks() in
  the model, so an enclosing assembly may state a sub-assembly's part's heat. `stated_twice`: each part stated by more
  than one line, `(their lines, "")` (the network warns: two lines add up, which is seldom meant).
- `thermal_nodes:<path>` and `thermal_links:<path>`: the thermal network's nodes and contacts for the scope at that
  path (`thermal_reader`), added when a network asks.

Kept for the run by the subtree's node (`memo("backbone")`), fresh outside one. P4: it solves through the run's
facet store (`aicad.analysis.kernel.stored`), `cable_resistance` and a scope's thermal nodes and links keyed by the
subtree's identity, the rest by their values."""
from aicad.analysis.backbone import Backbone
from aicad.analysis.entity_keys import CableKey, PartKey
from aicad.analysis.kernel.backbone_reader import _root as _root_part
from aicad.analysis.kernel.stored import identity, run_store
from aicad.cables import rules as cr
from aicad.cables.kernel.cable_lengths import cable_current, given_length
from aicad.cables.kernel.solve import solve_cable
from aicad.check_run import current, memo
from aicad.core.part import PartPattern, port_origin
from aicad.electrics.devices import PowerSupply
from aicad.errors import AicadError
from aicad.kernel.measure import circuits_for, records_of
from aicad.thermal import HeatSource
from aicad.traits import has


def _below_root(part) -> str:
    """`part`'s path below its model's root (`drv_x`), the spelling a `self.` reference takes."""
    return part.path.split(".", 1)[-1]


def built_nodes(node) -> list:
    """`node` and every Built below it, parents first."""
    out, todo = [], [node]
    while todo:
        b = todo.pop(0)
        out.append(b)
        todo.extend(b.children.values())
    return out


def _is_leaf(b) -> bool:
    return not b.children and b.part.kind not in ("tool", "assembly")


def _currents(node, cables) -> tuple:
    values = {}
    for c in cables:
        try:
            amps, origin = cable_current(node, c)
        except AicadError as err:
            values[CableKey(c.path)] = (None, f"{_below_root(c)}: {err}")
            continue
        powers = [p.power for p in c.ends if p.power is not None]
        if amps is None and powers and all(pw.role == "earth" for pw in powers):
            values[CableKey(c.path)] = (0.0, "a protective earth: no current in use")
            continue
        if amps is None:
            why = origin or "no load beyond it and no motor at its ends"
            values[CableKey(c.path)] = (None, f"{_below_root(c)}: its current is not known ({why}): give Cable(..., "
                                              f"current=), or state its heat in {type(_root_part(c)).__name__}"
                                              f".checks(): yield thermal.source(self.{_below_root(c)}, <W>)")
        else:
            values[CableKey(c.path)] = (float(amps), origin)
    return values, {}


def _drawn_length(owner_built, cable) -> float:
    """The cable's drawn length as built, mm: its free spans, its chain sections and its runs through clips."""
    solved = solve_cable(owner_built, cable)
    return float(solved.free_length + solved.chain_length + solved.held_length)


def _resistances(by_path: dict, cables) -> tuple:
    values = {}
    for c in cables:
        key, spec = CableKey(c.path), c.spec
        if spec.mm2 is None:
            values[key] = (None, f"{_below_root(c)}: {spec.name}'s core section is unpublished, so its resistance is "
                                 f"not known: give its current's heat with thermal.source(self.{_below_root(c)}, <W>)")
            continue
        given = given_length(c)
        if given is not None:
            length, how = float(given.value), "the length it comes in"
        else:
            owner = by_path.get(c.owner.path) if c.owner is not None else None
            try:
                length, how = _drawn_length(owner, c), "its drawn length as built"
            except (AicadError, AttributeError, TypeError) as err:
                values[key] = (None, f"{_below_root(c)}: its length could not be solved ({err})")
                continue
        mm2 = spec.mm2.value
        ohm = cr.loop_resistance(mm2, length)
        table = "IEC 60228 class 5 at 20°C"
        if ohm is None:  # a section between the table's (AWG 22's 0.326mm²): the nearest's, scaled by section
            near = min(cr.RESISTANCE, key=lambda k: abs(k - mm2))
            ohm = cr.loop_resistance(near, length) * near / mm2
            table = f"derived: IEC 60228 class 5's {near:g}mm² at 20°C, scaled by section"
        values[key] = (ohm, f"{mm2:.3g}mm² out and back over {length:.0f}mm ({how}), {table}")
    return values, {}


def _watts_out(walk, owner, feeds) -> tuple:
    """`(watts, None)`: what `owner`'s feed ports give (their circuits' draw, every load's), or `(None, why)` where
    any is not known: a feed with no draw or no volts, or a load on it with no figure (the draw counts only the loads
    with one, so the loss would be under-counted)."""
    total = 0.0
    for f in feeds:
        port = owner.ports.get(f)
        draw = None if port is None else walk.draw(port)
        if draw is None or draw.watts is None:
            return None, f"its {f} has no draw in watts (no circuit from it, or no volts)"
        unknown = [ld for ld in draw.loads if ld.amps is None]
        if unknown:
            ld = unknown[0]
            more = f" (and {len(unknown) - 1} more)" if len(unknown) > 1 else ""
            return None, (f"{_below_root(port_origin(ld.port).owner)}.{port_origin(ld.port).name} on its {f} draws no "
                          f"figure{more}: {ld.rule}")
        total += float(draw.watts.value)
    return total, None


def _losses(root_part, leaves: set) -> tuple:
    walk = circuits_for(root_part)
    found: dict = {}  # key -> [(eta, out, origin)] or a why
    unknown: dict = {}
    for circuit in walk:
        if circuit.kind != "power":
            continue
        for ld in circuit.loads:
            origin = port_origin(ld.port)
            owner = origin.owner
            key = PartKey(owner.path)
            if key not in leaves:
                continue
            pw = ld.port.power if ld.port.power is not None else origin.power
            spec = owner.spec if isinstance(owner, PowerSupply) else None
            eta, said = None, ""
            if pw is not None and pw.efficiency is not None and pw.feeds:
                eta, said = float(pw.efficiency), f"its {origin.name}'s efficiency={pw.efficiency:g}"
            elif spec is not None and spec.efficiency is not None and pw is not None and pw.feeds:
                eta, said = float(spec.efficiency), f"{spec.name}'s efficiency {spec.efficiency:g} (its catalogue row)"
            if eta is not None:
                out, why = _watts_out(walk, owner, pw.feeds)
                if out is None:
                    unknown[key] = (f"{_below_root(owner)}: its output's watts are not known ({why}), so its loss is "
                                    f"not either: give that load's draw, or state the loss in "
                                    f"{type(root_part).__name__}.checks(): yield "
                                    f"thermal.source(self.{_below_root(owner)}, <W>)")
                    continue
                found.setdefault(key, []).append((eta, out, said))
                continue
            if ld.amps is not None and ld.amps.value == 0:
                continue
            draws = "draws no figure" if ld.amps is None else f"draws {ld.amps}"
            unknown[key] = (f"{_below_root(owner)} {draws} on {origin.name} and aicad has no loss figure for it (no "
                            f"efficiency= on its Power, none in its catalogue entry): state its heat in "
                            f"{type(root_part).__name__}.checks(): yield thermal.source(self.{_below_root(owner)}, "
                            f"<W>)")
    values = {}
    for key, rows in found.items():
        if key in unknown:
            continue
        out = sum(r[1] for r in rows)
        eta = out / sum(r[1] / r[0] for r in rows) if out > 0 else rows[0][0]  # one η over its outputs
        values[key] = ((eta, out), "; ".join(r[2] for r in rows))
    for key, why in unknown.items():
        values[key] = (None, why)
    return values, {}


def _stated(root, node) -> tuple:
    """Each part's `thermal.source` records summed, `(W, their lines)`: every record of the whole model (`root`, the
    root's evaluated tree: an enclosing assembly may state the heat of a part of a sub-assembly) whose part is `node`
    or below it."""
    inside = node.part.path
    sums: dict = {}
    for b in built_nodes(root):
        if b.part.kind == "tool":
            continue
        for r in records_of(b):
            if not isinstance(r, HeatSource):
                continue
            targets = r.part.instances if isinstance(r.part, PartPattern) else (r.part,)
            for t in targets:
                if t.path != inside and not t.path.startswith(inside + "."):
                    continue
                watts, lines = sums.get(PartKey(t.path), (0.0, []))
                sums[PartKey(t.path)] = (watts + r.watts, [*lines, r.source or "thermal.source"])
    return sums


def _root_built(node):
    """The evaluated root of `node`'s model in this check run (the run's mass reader indexes every node), else
    `node` itself."""
    run = current()
    if run is None or run.mass is None:
        return node
    return run.mass.index.get(id(_root_part(node.part)), node)


def analysis_backbone(node, profile) -> Backbone:
    """The analysis backbone of `node`'s subtree (an evaluated `Built`), kept for the run."""
    store = memo("backbone")
    key = ("analysis", id(node), id(profile))
    found = None if store is None else store.get(key)
    if found is not None and found[0] is node:
        return found[1]
    nodes = [b for b in built_nodes(node) if b.part.kind != "tool"]
    by_path = {b.part.path: b for b in nodes}
    leaves = {PartKey(b.part.path) for b in nodes if _is_leaf(b)}
    cables = [b.part for b in nodes if has(b.part, "cable")]
    root_part = _root_part(node.part)
    entities = {"part": [PartKey(b.part.path) for b in nodes], "cable": [CableKey(c.path) for c in cables]}
    kept: dict = {}

    def stated() -> dict:
        if "v" not in kept:
            kept["v"] = _stated(_root_built(node), node)
        return kept["v"]

    providers = {
        "leaf": lambda: ({k: (True, "") for k in leaves}, {}),
        "cable_current": lambda: _currents(node, cables),
        "cable_resistance": lambda: _resistances(by_path, cables),
        "losses": lambda: _losses(root_part, leaves),
        "stated_heat": lambda: ({k: (w, ", ".join(lines)) for k, (w, lines) in stated().items()}, {}),
        "stated_twice": lambda: ({k: (lines, "") for k, (_, lines) in stated().items() if len(lines) > 1}, {}),
    }
    # P4: a cable's resistance reads its drawn length (OCCT's): keyed by the subtree's identity, never solved to key
    backbone = Backbone(entities, providers, digests={"cable_resistance": lambda: identity(node)}, store=run_store())
    if store is not None:
        store[key] = (node, backbone)
    return backbone
