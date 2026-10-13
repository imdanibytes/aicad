"""`cables_ok`'s rules measured (W1 spec §6, §7): each cable solved at the built pose (`kernel.cables`), each free
span whose ends the `by=` motions move apart sampled over their ranges with its bound (`parts.cable_path.sample`),
each chain's cables laid out by igus' rules (`parts.cable_rules.layout`). Each rule's message names its source and
the fix.

All lengths mm."""
import math
from contextvars import ContextVar
from dataclasses import dataclass

from aicad.checks import FAIL, PASS, Input
from aicad.core.part import port_origin
from aicad.kernel.cables import cable_plan, solve_cable
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.units import rel
from aicad.parts import cable_rules as cr
from aicad.parts.cable_path import Motion, room, sample

# one run's solved and sampled cables: (id(node), id(cable), the motions' ids) -> Facts (`run_checks` sets it)
_FACTS: ContextVar[dict | None] = ContextVar("aicad_cable_facts", default=None)


def _mm(x: float) -> str:
    return f"{round(x, 1) + 0.0:g}mm"


@dataclass
class Facts:
    """A cable as `cables_ok` reads it: `solved` at the built pose; each free span's `sampled` (None: no listed
    motion moves its ends apart: one length); `free` its worst free length (each span's worst, its bound in);
    `bound` the bounds summed."""

    solved: object
    sampled: list
    free: float
    bound: float


def _moved_by(motion, part) -> bool:
    """Whether `motion` moves `part`: it, or an assembly holding it, is among the motion's moving parts."""
    p = part
    while p is not None:
        if any(p is x for x in motion.moving):
            return True
        p = p.owner
    return False


def _move(node: Built, motion):
    """How `motion` moves a waypoint, in the world: a slide's ("shift", the world vector of 1mm along it), a swing's
    ("turn", its axis' origin, its axis), per degree."""
    from aicad.kernel.measure import _motion_trsf
    from aicad.kits.mech.swing import Swing

    if isinstance(motion, Swing):
        frame = port_frame(node, motion.about)
        return "turn", tuple(frame.origin), tuple(frame.n)
    v = _motion_trsf(node, motion.shift(motion.at + 1.0)).TranslationPart()
    return "shift", (v.X(), v.Y(), v.Z())


def stop_moves(node: Built, stop, motions) -> dict:
    """The motions (by index into `motions`) that move a free span's end `stop` (("port", port), ("fixed", chain) or
    ("moving", chain)), and how: a chain's fixed bracket moves as the chain does, its moving one with its slide too."""
    kind, what = stop
    out = {}
    for k, m in enumerate(motions):
        if kind == "port":
            moved = _moved_by(m, port_origin(what).owner)
        else:
            moved = _moved_by(m, what) or (kind == "moving" and any(what is c for c in getattr(m, "chains", ())))
        if moved:
            out[k] = _move(node, m)
    return out


def facts(node: Built, cable, motions) -> Facts:
    """`cable` solved as built and each of its free spans sampled over `motions` (W1 spec §4), once per run."""
    from aicad.kits.mech.swing import Swing

    store = _FACTS.get()
    key = (id(node), id(cable), tuple(id(m) for m in motions))
    if store is not None and key in store:
        return store[key]
    solved = solve_cable(node, cable, None, cable_plan(node, cable))
    ranges = [Motion(m.lo, m.hi, m.at, turn=isinstance(m, Swing)) for m in motions]
    sampled, free, bound = [], 0.0, 0.0
    for f in solved.free:
        moves_a, moves_b = stop_moves(node, f.stop_a, motions), stop_moves(node, f.stop_b, motions)
        if moves_a == moves_b:  # moved together, or not at all: one length
            sampled.append(None)
            free += f.length
            continue
        s = sample(f.way_a, f.way_b, f.radius, moves_a, moves_b, ranges)
        sampled.append(s)
        free += s.worst if not math.isnan(s.worst) else f.length
        bound += s.bound
    out = Facts(solved, sampled, free, bound)
    if store is not None:
        store[key] = out
    return out


def pose_text(motions, keys, positions) -> str:
    """A sampled pose as `-o` overrides where each motion's place is a parameter's own value (`-o x_pos=150mm`,
    `aicad.parts.cable_checks.override_of`), else as the motions' labels (`x.plate at 150mm`)."""
    from aicad.kits.mech.swing import Swing
    from aicad.parts.cable_checks import override_of

    out = []
    for k, p in zip(keys, positions):
        m = motions[k]
        name = override_of(m)
        value = round(p, 3) + 0.0
        out.append(f"-o {name}={value:g}{'deg' if isinstance(m, Swing) else 'mm'}" if name else m.label(value))
    return " ".join(out) if all(t.startswith("-o ") for t in out) else ", ".join(out)


# --- chains -----------------------------------------------------------------------------------------------------------

def chain_cables(chain) -> tuple:
    """Every cable in the model that rides `chain`, in tree order (Decision 19)."""
    from aicad.parts.cables import model_cables

    return tuple(c for c in model_cables(chain) if any(chain is x for x in c.chains))


def chain_layout(chain) -> "cr.Layout":
    """`chain`'s cables laid across its width (`cable_rules.layout`), each named by its path."""
    s = chain.spec
    items = [(c.path, c.spec.od.value, None if c.spec.g_per_m is None else c.spec.g_per_m.value, c.path)
             for c in chain_cables(chain)]
    sep = chain.separator_t()
    return cr.layout(items, s.inner_w.value, s.inner_h.value, None if sep is None else sep.value)


def _passing_chain(need_r: float, need_w: float, need_h: float) -> str:
    """The smallest catalogue chain (by R, then inner width) whose R, inner width and height hold `need_*`
    (Decision 22)."""
    from aicad.parts.frame_data import CHAINS

    found = sorted((c for c in CHAINS.values() if c.r.value >= need_r - 1e-9 and c.inner_w.value >= need_w - 1e-9
                    and c.inner_h.value >= need_h - 1e-9), key=lambda c: (c.r.value, c.inner_w.value))
    return found[0].name if found else "none in the catalogue: a chain of your own (DragChain(spec=ChainSpec(...)))"


def _names(chain) -> dict:
    """Each cable's spec name by its path, for a layout's line."""
    return {c.path: c.spec.name for c in chain_cables(chain)}


def _layout_text(chain, lay) -> str:
    names = _names(chain)
    out = []
    for i, path in enumerate(lay.names):
        out.append(names.get(path, path))
        if i < len(lay.separators) and lay.separators[i]:
            out.append("sep")
    return "| " + " | ".join(out) + " |"


# --- the per-cable rules ----------------------------------------------------------------------------------------------

def _span_text(free) -> str:
    return f"its span {free.index} ({free.a} to {free.b})"


def _bend(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    if not cable.chains:
        return PASS, "rides no chain: its free spans' turns are the turn rule's", None, ()
    lines, failed = [], []
    for chain in cable.chains:
        s = chain.spec
        need = spec.radius(True)
        inner = s.r.value - (s.inner_h.value - spec.od.value) / 2
        line = (f"{rel(node, chain)} bends at R{s.r.value:g} ({s.name}): {spec.name} needs R{need:g} "
                f"({spec.k_moving.value:g}·{spec.od.value:g}mm, {spec.k_moving.source.title}); its inner wall at "
                f"R{inner:g} (R − (hi − d)/2)")
        if s.r.value < need - 1e-9:
            stiff = max(chain_cables(chain), key=lambda c: c.spec.radius(True))
            lay = chain_layout(chain)
            failed.append(f"{line}: too tight ({cr.IGUS_RADIUS.title}): "
                          f"{_passing_chain(stiff.spec.radius(True), sum(lay.slots), max(lay.slots))}, the smallest "
                          f"catalogue chain that bends at R{stiff.spec.radius(True):g} or more (its stiffest cable, "
                          f"{stiff.spec.name}) and holds its cables' {_mm(sum(lay.slots))} of slots")
        else:
            lines.append(line)
    if failed:
        return FAIL, "; ".join(failed), None, ()
    return PASS, "; ".join(lines), None, ()


def _movable(free):
    """The end of a span to move (Decision 10): a clip, a junction or a plain port, never a chain's bracket or a
    part's own cable exit; `(label, other's label)`."""
    from aicad.parts.cables import is_exit

    a_ok = free.stop_a[0] == "port" and not is_exit(free.stop_a[1])
    return (free.a, free.b) if a_ok else (free.b, free.a)


def _turn(node, decl, f: Facts):
    cable, spec = decl.cable, decl.cable.spec
    for free, s in zip(f.solved.free, f.sampled):
        at_pose = None if s is None else s.broken
        if free.span is None or at_pose is not None:
            k = spec.k_moving if free.moving else spec.k_fixed
            where = "as built" if free.span is None else f"at {pose_text(decl.motions, s.motions, at_pose)}"
            need = room(free.way_a, free.way_b, free.radius)
            have = math.dist(free.way_a.point, free.way_b.point)
            move, other = _movable(free)
            fix = (f"a turn this sharp needs {_mm(need)}: move {move} {_mm(need - have)} further from {other}, or turn "
                   f"its port toward it" if need is not None else
                   f"no distance along that line gives one: turn {move}'s port (its n) toward {other}")
            message = (f"{_span_text(free)} can't turn at R{free.radius:g} "
                       f"({'k_moving' if free.moving else 'k_fixed'} {k.value:g}·{spec.od.value:g}mm, "
                       f"{k.source.title}) {where}: {_mm(have)} between them, {fix}")
            if spec.stock is not None:  # a stock lead's 10·d is aicad's choice: a warning
                return PASS, message + ", or allow('cable-turn', reason=...)", "cable-turn", ()
            return FAIL, message, None, ()
    radii = sorted({(fr.radius, fr.moving) for fr in f.solved.free})
    words = ", ".join(f"R{r:g} ({'k_moving: its ends move apart' if m else 'k_fixed'})" for r, m in radii)
    return PASS, f"every free span turns at its radius as built and at every sampled pose: {words}", None, ()


def _rated(node, decl, f: Facts):
    from aicad.parts.cable_data import CABLES

    cable, spec = decl.cable, decl.cable.spec
    if not cable.chains and not any(fr.moving for fr in f.solved.free):
        return PASS, "flexes nowhere (no chain, no span across motions): any cable serves", None, ()
    if spec.flex_rated:
        return PASS, f"{spec.name} is rated for a moving chain ({spec.k_moving.source.title})", None, ()
    radius = min((c.spec.r.value for c in cable.chains), default=None)
    fits = sorted((c for c in CABLES.values() if c.flex_rated and c.cores >= spec.cores
                   and (radius is None or c.radius(True) <= radius + 1e-9)), key=lambda c: c.od.value)
    use = fits[0].name if fits else "a chain-rated cable (none in the catalogue bends that tight: a larger chain)"
    return PASS, (f"{spec.name} is not rated for a moving chain or span (igus' failure modes: strands fatigue, cores "
                  f"corkscrew, the jacket wears; Kabelschlepp p.2.08): laid at 10·d, its life refused: {use}, or "
                  f"allow('cable-unrated', reason=...)"), "cable-unrated", ()


CABLE_RULES = {"bend": _bend, "turn": _turn, "rated": _rated}


def measure_cable_rule(node: Built, decl):
    """`decl` (a `CableRule`) on its cable, solved and sampled once per run (`facts`)."""
    from aicad.kernel.measure import _result

    f = facts(node, decl.cable, decl.motions)
    status, message, warns, inputs = CABLE_RULES[decl.rule](node, decl, f)
    return _result(node, decl, status, message, warns=warns, inputs=inputs)


# --- the per-chain rules ----------------------------------------------------------------------------------------------

def measure_chain_rule(node: Built, decl):
    """`decl` (a `ChainRule`) on its chain and every cable in the model riding it (Decision 19)."""
    from aicad.kernel.measure import _result

    chain, s = decl.chain, decl.chain.spec
    lay = chain_layout(chain)
    text = _layout_text(chain, lay)
    hi, bi, slots = s.inner_h.value, s.inner_w.value, sum(lay.slots)
    name = rel(node, chain)
    warns, inputs = None, ()
    if decl.rule == "slot":
        names = _names(chain)
        over = [(names.get(n, n), sl) for n, sl in zip(lay.names, lay.slots) if sl > hi + 1e-9]
        if over:
            n, sl = over[0]
            status = FAIL
            message = (f"{n}'s slot is {_mm(sl)} (d + max(0.1·d, 1mm), {cr.IGUS_FILL.title}), over {name}'s {_mm(hi)} "
                       f"inner height: a taller chain ({_passing_chain(s.r.value, bi, sl)})")
        else:
            status = PASS
            message = (f"each slot fits the {_mm(hi)} inner height: " + ", ".join(
                f"{names.get(n, n)} {_mm(sl)}" for n, sl in zip(lay.names, lay.slots)) + f" ({cr.IGUS_FILL.title})")
    elif decl.rule == "width":
        sep = chain.separator_t()
        if slots > bi + 1e-9:
            status = FAIL
            message = (f"{text}: {_mm(slots)} of slots in {_mm(bi)}: a wider chain "
                       f"({_passing_chain(s.r.value, slots, max(lay.slots))})")
        elif sep is not None and slots + lay.count * sep.value > bi + 1e-9:
            used = slots + lay.count * sep.value
            status = FAIL
            wider = _passing_chain(s.r.value, used, max(lay.slots))
            message = (f"{text}: {_mm(slots)} of slots and {lay.count} separator{'s' if lay.count != 1 else ''} of "
                       f"{_mm(sep.value)} in {_mm(bi)}: a wider chain ({wider})")
        elif sep is not None or not lay.count:
            status = PASS
            message = (f"{text}: {_mm(lay.used)} of {_mm(bi)}" + ("" if lay.count else ", no separator needed")
                       + f" ({cr.KABEL_FILL.title})")
        else:
            bound = (bi - slots) / lay.count
            status, warns = PASS, "chain-separator"
            message = (f"{text}: {_mm(slots)} of slots and {lay.count} separator{'s' if lay.count != 1 else ''} in "
                       f"{_mm(bi)}: passes for a separator up to {_mm(bound)}; its thickness is unpublished: give "
                       f"DragChain(..., separator=), or allow('chain-separator', reason=...)")
    elif decl.rule == "stack":
        if slots > bi + 1e-9:
            status = FAIL
            message = (f"{name}'s cables need a second row ({_mm(slots)} of slots in {_mm(bi)}): stacked cables need "
                       f"a shelf above 0.5 m/s and 10,000 strokes a year ({cr.IGUS_SHELF.title}), and aicad lays none: "
                       f"a wider chain ({_passing_chain(s.r.value, slots, max(lay.slots))})")
        else:
            status = PASS
            message = f"one row, the heaviest at the walls: {text} ({cr.IGUS_SEPARATE.title})"
        names, sep = _names(chain), chain.separator_t()
        inputs = (Input("chain", chain.path, "declared", s.name),  # the cut list's chains block reads this record
                  Input("layout", text, "derived", cr.IGUS_SEPARATE.title),
                  Input("slots", ", ".join(f"{names.get(n, n)} {_mm(sl)}" for n, sl in zip(lay.names, lay.slots)),
                        "derived", cr.IGUS_FILL.title),
                  Input("separator", "unpublished" if sep is None else _mm(sep.value),
                        "typical" if sep is None else "declared", ""),
                  Input("fill", f"{100 * cr.fill(lay.ods, bi, hi):.0f}%", "derived", cr.KABEL_FILL.title))
    elif decl.rule == "fill":
        share = cr.fill(lay.ods, bi, hi)
        compartments, start = [], 0
        spare = max(bi - slots, 0.0) / max(len(lay.ods), 1)
        for i in range(len(lay.ods)):
            if i == len(lay.ods) - 1 or lay.separators[i]:
                group = lay.ods[start:i + 1]
                width = sum(lay.slots[start:i + 1]) + spare * len(group)
                compartments.append(sum(math.pi * d * d / 4 for d in group) / (width * hi))
                start = i + 1
        status = PASS
        message = f"{100 * share:.0f}% of {name}'s {bi:g} x {hi:g}mm section"
        if max(compartments) > cr.FILL_MAX.value + 1e-9:
            warns = "chain-fill"
            message += (f"; a compartment is {100 * max(compartments):.0f}% full, over {100 * cr.FILL_MAX.value:.0f}% "
                        f"({cr.KABEL_FILL.title}): a wider chain, or allow('chain-fill', reason=...)")
        else:
            message += f"; each compartment under 60% ({cr.KABEL_FILL.title})"
    elif decl.rule == "narrow":
        status = PASS
        if bi < cr.NARROW.value * hi:
            message = f"{_mm(bi)} wide, under 2·hi ({_mm(2 * hi)}): Kabelschlepp says it 'may become unstable'"
            if s.r.value > cr.NARROW_R.value * s.outer_h.value:
                warns = "chain-narrow"
                message += (f", and its R{s.r.value:g} is over 3x its link's {_mm(s.outer_h.value)}: a wider chain, or "
                            f"allow('chain-narrow', reason=...)")
            else:
                message += f" (its R{s.r.value:g} under 3x its link's height: info)"
        else:
            message = f"{_mm(bi)} wide, at least 2·hi"
    else:  # mass
        cables = chain_cables(chain)
        per_m = sum(c.spec.g_per_m.value for c in cables if c.spec.g_per_m is not None) / 1000
        unknown = [c.spec.name for c in cables if c.spec.g_per_m is None]
        status = PASS
        unweighed = f" (no weight published for {', '.join(unknown)})" if unknown else ""
        message = (f"its cables weigh {per_m:.2g}kg/m{unweighed}"
                   f" against the {cr.FILL_TYPICAL.value:g}kg/m fill its body counts ({cr.CHAIN_FILL_TYPICAL.title}: "
                   f"R1's envelope): mass() counts them twice")
    return _result(node, decl, status, message, warns=warns, inputs=inputs)
