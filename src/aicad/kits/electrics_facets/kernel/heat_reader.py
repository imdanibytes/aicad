"""The electrics kit's backbone views (analysis layer spec §2.8, steps P2-P3): what its plugins read from an evaluated
subtree (`aicad.analysis.kernel.subtree.Subtree`), each a `KitView` of the kit, read lazily by the core's
`analysis_backbone`:

- `cable_current`: each cable's `(amps or None, its rule or why none)`, as `cables_ok` reads it (`cable_current`).
- `cable_resistance`: each cable's `(Ω or None, how or why none)`: `cables.rules.loop_resistance` at 20°C over its
  length (the length it comes in, else its drawn length as built: its cut length, `cables_ok`'s, adds its slack and
  its ends).
- `cable_carriers`: each cable's `(how many of its cores carry its current, which)`, from its cores' landing.
- `losses`: `((η, output W) or None, origin or why)` for each part that passes power through at an efficiency (its
  `Power.into(efficiency=)`, or a supply's catalogue `efficiency`), by its feeds' draw, whether a cable feeds it or
  not (a supply's mains lead is often left out); and for each load on a power circuit with no loss figure, None, its
  why naming the `thermal.source` line that states it.
- `rule_losses` (heat round two): each part on a power circuit as a load with no efficiency that a loss rule of the
  kit covers (`aicad.kits.electrics_facets.loss_data`: a stepper's windings, a driver, a governor, a contactor, a
  spindle's body, a part with `heat_share`), `(W, how)` summed over its loads; such a part is in `losses` only where
  another of its loads has no figure.
- `stated_heat`: each part's `thermal.source` records summed, `(W, their lines)`: read from every part's checks() in
  the model, so an enclosing assembly may state a sub-assembly's part's heat. `stated_twice`: each part stated by more
  than one line, `(their lines, "")` (the network warns: two lines add up, which is seldom meant).

`cable_resistance` is keyed by the subtree's identity (its drawn lengths are OCCT's), the rest by their values.
`heat_of(node, profile)`: the kit's facets solved on a subtree (`aicad analyse`'s whole-model facets). The subtree's
backbone itself (`analysis_backbone`, `built_nodes`) is the core's, `aicad.analysis.kernel.subtree`."""
from aicad.analysis.entity_keys import CableKey, EntityKey, PartKey
from aicad.analysis.kernel.subtree import analysis_backbone, built_nodes
from aicad.analysis.kits import default_fallbacks
from aicad.analysis.records import Stated
from aicad.kits.wiring import rules as cr
from aicad.kits.wiring.kernel.cable_lengths import cable_current, given_length
from aicad.kits.wiring.kernel.solve import solve_cable
from aicad.core.graph import root_of
from aicad.core.part import PartPattern, port_origin
from aicad.core.pins import SIGNALS
from aicad.core.thing import Thing
from aicad.kits.devices.devices import PowerSupply
from aicad.errors import AicadError
from aicad.kits.wiring.landing import RAILS
from aicad.kits.wiring.circuits import circuits_for
from aicad.kernel.measure import records_of
from aicad.kits.wiring.landing import landings_for
from aicad.kits.electrics_facets.loss_data import rule_loss


def _below_root(part) -> str:
    """`part`'s path below its model's root (`drv_x`), the spelling a `self.` reference takes."""
    return part.path.split(".", 1)[-1]


def _signal(cable) -> bool:
    """Whether `cable` is on a signal circuit (W3 Decision 13: a pull-up's few mA, never a heat source)."""
    walk = circuits_for(root_of(cable))
    found = None if walk.refused(cable) is not None else walk.of(cable)
    return found is not None and found.kind == "signal"


def currents(sub) -> tuple:
    """`cable_current`: each cable's `(amps or None, its rule or why none)`."""
    values = {}
    for c in sub.cables:
        try:
            amps, origin = cable_current(sub.node, c)
        except AicadError as err:
            values[CableKey(c.path)] = (None, f"{_below_root(c)}: {err}")
            continue
        powers = [p.power for p in c.ends if p.power is not None]
        if amps is None and powers and all(pw.role == "earth" for pw in powers):
            values[CableKey(c.path)] = (0.0, "a protective earth: no current in use")
            continue
        if amps is None and _signal(c):  # no pull-up given (O5 T3): a signal's heat is nil, as its 5mA read before
            values[CableKey(c.path)] = (0.0, f"{origin}: a signal: no heat in use")
            continue
        if amps is None:
            why = origin or "no load beyond it and no motor at its ends"
            values[CableKey(c.path)] = (None, f"{_below_root(c)}: its current is not known ({why}): give Cable(..., "
                                              f"current=), or state its heat in {type(root_of(c)).__name__}"
                                              f".checks(): yield thermal.source(self.{_below_root(c)}, <W>)")
        else:
            values[CableKey(c.path)] = (float(amps), origin)
    return values, {}


def _drawn_length(owner_built, cable) -> float:
    """The cable's drawn length as built, mm: its free spans, its chain sections and its runs through clips."""
    solved = solve_cable(owner_built, cable)
    return float(solved.free_length + solved.chain_length + solved.held_length)


def resistances(sub) -> tuple:
    """`cable_resistance`: each cable's `(Ω or None, how or why none)`."""
    values, by_path = {}, sub.by_path
    for c in sub.cables:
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


# The pins whose cores carry a power circuit's current: its poles, a winding's ends and a contact it is switched by.
CARRY = ("+", "-", "L", "N", "coil", "com", "no", "nc")


def carriers(sub) -> tuple:
    """`cable_carriers`: each cable's `(n, which)`: its I²R is n times one core's at the cable's whole current. Each
    pole or winding end its cores land on carries that current once (a pair 2, one pole's wire 1, a stepper's four
    coil ends 4: both phases on, as `loss_data` takes its windings; a switch's common and its contact 2, in series); k
    cores in parallel on one share it, 1/k of a core's loss. A return with no pole beside it brings back what the
    cable's signals take out: they are its other pole. A cable with no core landed on such a pin: every core but its
    earth, assumed."""
    root = landings_for(sub.root_part)
    values = {}
    for c in sub.cables:
        landing, poles, signals = root.of(c), {}, []
        for core in () if landing is None else landing.cores:
            pin = next((t.pin for t in (*core.a, *core.b) if t.pin.role in CARRY), None)
            if pin is not None:
                poles.setdefault(pin.role if pin.net is None or pin.role in RAILS else
                                 pin.net if pin.role == "coil" else f"{pin.net} {pin.role}", []).append(core)
            elif core.how == "unmodelled":  # a cord's blue: the line's current comes back in it
                poles.setdefault("N", []).append(core)
            elif any(t.pin.role in SIGNALS for t in (*core.a, *core.b)):
                signals.append(core)
        if signals and set(poles) == {"-"}:
            poles["its signals"] = signals
        if poles:
            n, how = sum(1.0 / len(cores) for cores in poles.values()), f"cores carrying it, on {', '.join(poles)}"
            if any(len(cores) > 1 for cores in poles.values()):
                how += " (parallel cores share it)"
        else:
            n, how = float(c.spec.loaded_cores()), "cores carrying it: every core but an earth, assumed"
        values[CableKey(c.path)] = (n, how)
    return values, {}


def _watts_out(walk, owner, feeds) -> tuple:
    """`(watts, None)`: what `owner`'s feed ports give (their circuits' draw, every load's), or `(None, why)` where
    any is not known: a feed with no draw or no volts, or a load on it with no figure (the draw counts only the loads
    with one, so the loss would be under-counted)."""
    total = 0.0
    for f in feeds:
        port = owner.ports.get(f)
        draw = None if port is None else walk.draw(port)
        if draw is not None and not draw.loads:  # nothing on it
            continue
        if draw is None or draw.watts is None:
            return None, f"its {f} has no draw in watts (its circuit is refused, or no volts)"
        unknown = [ld for ld in draw.loads if ld.amps is None]
        if unknown:
            ld = unknown[0]
            more = f" (and {len(unknown) - 1} more)" if len(unknown) > 1 else ""
            return None, (f"{_below_root(port_origin(ld.port).owner)}.{port_origin(ld.port).name} on its {f} draws no "
                          f"figure{more}: {ld.rule}")
        total += float(draw.watts.value)
    return total, None


def losses(sub) -> tuple:
    """`losses`: each pass-through with an efficiency and each load on a power circuit with no loss figure, `((η,
    output W) or None, origin or why)`."""
    return _losses(sub)[0]


def rule_losses(sub) -> tuple:
    """`rule_losses`: each part a loss rule covers, `(W, how)`."""
    return _losses(sub)[1]


def _losses(sub) -> tuple:
    if "losses" not in sub.kept:
        sub.kept["losses"] = _read_losses(sub)
    return sub.kept["losses"]


def _efficiency(owner, name: str, pw) -> tuple | None:
    """`(η, its words)` of `owner`'s input `name` (its Power `pw`) that passes power on to its `feeds`; None: no such
    input, or no efficiency known."""
    if pw is None or not pw.feeds:
        return None
    if pw.efficiency is not None:
        return float(pw.efficiency), f"its {name}'s efficiency={pw.efficiency:g}"
    spec = owner.spec if isinstance(owner, PowerSupply) else None
    if spec is not None and spec.efficiency is not None:
        return float(spec.efficiency), f"{spec.name}'s efficiency {spec.efficiency:g} (its catalogue row)"
    return None


def _read_losses(sub) -> tuple:
    root_part, leaves = sub.root_part, sub.leaves
    walk = circuits_for(root_part)
    found: dict = {}  # key -> [(eta, out, origin)] or a why
    unknown: dict = {}
    ruled: dict = {}  # key -> [(W, how)]
    # what a part passes on is lost by what is drawn from it, whether or not a cable brings its input
    for key in sorted(leaves):
        owner = sub.by_path[key.path].part
        for name, port in owner.ports.items():
            passed = _efficiency(owner, name, port.power)
            if passed is None:
                continue
            out, why = _watts_out(walk, owner, port.power.feeds)
            if out is None:
                unknown[key] = (f"{_below_root(owner)}: its output's watts are not known ({why}), so its loss is not "
                                f"either: give that load's draw, or state the loss in {type(root_part).__name__}"
                                f".checks(): yield thermal.source(self.{_below_root(owner)}, <W>)")
                continue
            found.setdefault(key, []).append((passed[0], out, passed[1]))
    for circuit in walk:
        if circuit.kind != "power":
            continue
        for ld in circuit.loads:
            origin = port_origin(ld.port)
            owner = origin.owner
            key = PartKey(owner.path)
            if key not in leaves or _efficiency(owner, origin.name, origin.power) is not None:
                continue
            if ld.amps is not None and ld.amps.value == 0:
                continue
            rule = rule_loss(owner, ld, circuit, walk)
            if rule is not None:
                ruled.setdefault(key, []).append((float(rule[0]), f"{origin.name}: {rule[1]}"))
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
    rules = {k: (sum(w for w, _ in rows), "; ".join(h for _, h in rows)) for k, rows in ruled.items()
             if k not in unknown}
    return (values, {}), (rules, {})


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
            if not isinstance(r, Stated) or r.facet != "heat":  # `thermal.source`, by the facet it states
                continue
            targets = r.part.instances if isinstance(r.part, PartPattern) else (r.part,)
            for t in targets:
                if t.path != inside and not t.path.startswith(inside + "."):
                    continue
                key = EntityKey("thing", t.path) if isinstance(t, Thing) else PartKey(t.path)
                watts, lines = sums.get(key, (0.0, []))
                sums[key] = (watts + r.stated(), [*lines, r.source or "a stated heat"])
    return sums


def _stated_of(sub) -> dict:
    if "stated" not in sub.kept:
        sub.kept["stated"] = _stated(sub.root_built(), sub.node)
    return sub.kept["stated"]


def stated_heat(sub) -> tuple:
    """`stated_heat`: each part's `thermal.source` records summed, `(W, their lines)`."""
    return {k: (w, ", ".join(lines)) for k, (w, lines) in _stated_of(sub).items()}, {}


def stated_twice(sub) -> tuple:
    """`stated_twice`: each part stated by more than one line, `(their lines, "")`."""
    return {k: (lines, "") for k, (_, lines) in _stated_of(sub).items() if len(lines) > 1}, {}


def heat_of(node, profile) -> dict:
    """`heat`, `current` and `resistance` on `node`'s subtree, facet -> `FacetValue` (their fallback writers)."""
    wanted = ("heat", "current", "resistance")
    return analysis_backbone(node, profile).solve(wanted, fallbacks=default_fallbacks())
