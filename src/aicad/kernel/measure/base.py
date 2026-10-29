"""What every part of the check runner shares (`aicad.kernel.measure`): the zero below which overlaps and gaps are
noise (`_EPS`), the kernel-failure exception, a check's result and its message (`_result`, `_own_message`), each
node's unit and its placed and local bodies, the frame a message's points are given in, and which parts are cables."""

import dataclasses
import re
from collections.abc import Callable

from OCP.TopLoc import TopLoc_Location

from aicad.check_run import memo
from aicad.checks import CheckResult, Declaration, Gap
from aicad.core.graph import ModelError
from aicad.core.part import PartPattern, Port
from aicad.diagnostics import point_text
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built
from aicad.kernel.units import memoised, resolve


_EPS = 1e-6  # mm and mm³: overlaps, gaps and bounding-box excess below this are zero


OnError = Callable[[Exception], "tuple[str, str | None] | tuple[str, str | None, str | None] | None"]




def circuits_for(root):
    """`root`'s `Circuits` (W3, Decision 8): walked once per run (`run_checks` keeps them), fresh outside one."""
    from aicad.parts.circuits import circuits

    store = memo("circuits")  # W3 (Decision 8): by the root's id
    if store is None:
        return circuits(root)
    found = store.get(id(root))
    if found is None or found[0] is not root:
        found = store[id(root)] = (root, circuits(root))
    return found[1]


def landings_for(root):
    """`root`'s `Landings` (W5 spec §2, `aicad.parts.landing`): landed once per run as the circuits are walked
    (`run_checks` keeps them), fresh outside one, and again for a root re-recorded since (its cables are new).

    Every consumer (the nets, `wiring_ok`, the outputs) lands from the machine's root, as `electrics_ok` walks its
    circuits from it: a landing depends on every cable below the root (which cable lands first at a junction, how a
    strip's pins are shared out), so a sub-assembly landed on its own may land differently."""
    from aicad.parts.circuits import cables_below
    from aicad.parts.landing import landings

    store = memo("landings")  # by the root's id
    if store is None:
        return landings(root)
    found = store.get(id(root))
    if found is None or found[0] is not root or not _same_cables(found[1].cables, cables_below(root)):
        found = store[id(root)] = (root, landings(root))
    return found[1]


def nets_for(root):
    """`root`'s `Nets` (W5 spec §3, `aicad.parts.nets`): joined once per run from `landings_for(root)` (kept beside
    it, and again whenever the landings are new), fresh outside one."""
    from aicad.parts.nets import nets

    landed = landings_for(root)
    store = memo("nets")  # by the root's id
    if store is None:
        return nets(root, landed)
    found = store.get(id(root))
    if found is None or found[0] is not root or found[1].landings is not landed:
        found = store[id(root)] = (root, nets(root, landed))
    return found[1]


def _same_cables(kept: tuple, now: tuple) -> bool:
    """Whether the cables a kept landing was made from are still `now`'s, one for one (a re-record makes new ones;
    the kept ones are held by it, so their ids are not reused)."""
    return len(kept) == len(now) and all(a is b for a, b in zip(kept, now))


class _KernelFailure(Exception):
    """An OCCT call failed or did not finish; caught and turned into a result."""


def aicad_errors_only(err: Exception) -> tuple[str, str | None, str | None] | None:
    """The default `on_error`: an `AicadError` fails its check with its own
    message, source and code; anything else propagates."""
    return (str(err), err.source, err.code) if isinstance(err, AicadError) else None


def _names(message: str, path: str) -> bool:
    """Whether `message` names `path` as whole path components: `holder.a`
    is named in "holder.a has no body" and "see holder.a.", not in
    "holder.ab ...", "xholder.a ..." or "holder.a.b ..."."""
    return re.search(rf"(?<![\w.]){re.escape(path)}(?!\w|\.\w)", message) is not None


def _own_message(err: AicadError, check_path: str) -> str:
    """The error's message without its `path: ` prefix when that path is
    the check's own (`check_path`, already a column of the result) or the
    message already names it (`holder.a has no body to measure`), so a check
    result never repeats it; otherwise the full `path: message`."""
    if err.path is None or err.path == check_path or _names(err.message, err.path):
        return err.message
    return str(err)


def _unit_of(node: Built, part, decl: Declaration) -> Built:
    """A sweep's unit (A1): any part below `node`, as the kit's declaration vouched for it (`resolve(named=False)`).
    Kept for the run (W3 speed pass: a sweep asks at every pose); a refusal is raised each time."""
    return memoised("unit_of", node, part, lambda: resolve(node, part, decl, named=False))


def _units(built: Built) -> list[Built]:
    """What a check measures one by one: a pattern group's instances, else
    `built` itself (a part or an assembly, with all its bodies); a drag chain
    its closed envelope (`_measured`)."""
    return [_measured(u) for u in (built.children.values() if isinstance(built.part, PartPattern) else [built])]


def _measured(unit: Built) -> Built:
    """`unit` as a check measures it (W1 review fix, soundness 3): a `DragChain` its closed envelope where it is built
    (`kernel.chains.envelope_of`: R1's solid, which its crossbars and cables fill; it is drawn as its open channel),
    an assembly holding one (at any depth) with each such chain so (fix batch 2: measured whole, it read the open
    channel), made once for the placed unit and kept on it (one object, so a sweep's pairs keyed by it stay one); any
    other unit itself."""
    from aicad.kernel.chains import envelope_of, is_chain

    found = unit.__dict__.get("_measured_envelope")
    if found is not None:
        return found
    if is_chain(unit.part):
        found = envelope_of(unit, {})
    else:
        children = {k: c if c.part.kind == "tool" else _measured(c) for k, c in unit.children.items()}
        same = all(children[k] is c for k, c in unit.children.items())
        found = unit if same else dataclasses.replace(unit, children=children)
    unit.__dict__["_measured_envelope"] = found  # itself too: a tree is walked once
    return found


def _result(node: Built, decl: Declaration, status: str, message: str, measured=None, expected=None, *,
            code: str | None = None, location=None, marks=(), said: bool = False, warns: str | None = None,
            inputs=(), trail=()) -> CheckResult:
    """A check's result. `said`: the message already says where (a gap's nearest points), so the text form adds
    no location line (`local_location` is left unset). `warns`: a passing check's allowable warning code, `inputs`
    an engineering check's record (G2b)."""
    ports = tuple(p for p in (decl.a, decl.b) if isinstance(p, Port)) if isinstance(decl, Gap) else ()
    return CheckResult(decl.label, node.part.path, status, message, measured, expected, decl.source,
                       code=code, location=location, ports=ports, marks=tuple(marks), trail=tuple(trail),
                       local_location=None if location is None or said else node.to_local(location),
                       warns=warns, inputs=tuple(inputs))


def _local_text(node: Built, point) -> str:
    """`(x, y, z)mm`: a world point in `node`'s own frame, rounded to 0.01mm (L1: what a failure names)."""
    return point_text(node.to_local(point))


def _placed_bodies(node: Built):
    """`(built, body)` for every body in `node`'s subtree, as placed (a
    `Tool` child left out: it only cuts)."""
    if node.body is not None:
        yield node, node.body
    for child in node.children.values():
        if child.part.kind != "tool":
            yield from _placed_bodies(child)


def _local_bodies(node: Built):
    """`(built, shape)` for every body in `node`'s subtree, as modelled (a
    `Tool` child left out: it only cuts)."""
    if node.local_body is not None:
        yield node, node.local_body.shape
    for child in node.children.values():
        if child.part.kind != "tool":
            yield from _local_bodies(child)


def _shape(built: Built):
    solids = built.solids()
    if not solids:
        raise ModelError(f"{built.part.path} has no body to measure", path=built.part.path, code="needs-body")
    return built.shape


def _in_frame_of(node: Built, shape):
    """`shape` (placed, in the world) in `node`'s own frame: what its part's levels and offsets are in."""
    return shape if node.placement is None else shape.Moved(TopLoc_Location(node.placement.Inverted()))


def _mm_text(value: float) -> str:
    """A length in mm as `Stack.explain` shows it (to 6 places, no trailing zeros): a real miss is never rounded
    to 0."""
    return f"{round(value, 6) + 0.0:g}"


def _is_cable(part) -> bool:
    from aicad.kernel.cables import is_cable

    return is_cable(part)


def _is_wiring(part) -> bool:
    from aicad.kernel.cables import is_wiring

    return is_wiring(part)


def _mm3(x: float) -> str:
    """A follower's position (mm) to three decimals, a float's -1e-12 as 0, never "-0" (G2b final fixes)."""
    return f"{round(x, 3) + 0.0:g}"
