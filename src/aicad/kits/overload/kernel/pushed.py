"""`overload.push` read from the build: the part meshed, finer and finer, and its loads and the faces a case moves put on each
mesh as `overload.carries_ok` puts them; `aicad.kits.overload.pushing` has CalculiX solve them."""
from dataclasses import replace

import numpy as np

from aicad.analysis.kernel.compose import solved
from aicad.analysis.kernel.mesher import MeshRefused
from aicad.analysis.kernel.part_mesh import view as mesh_view
from aicad.analysis.kernel.stored import identity
from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.kernel.measure.base import check_result
from aicad.kits.overload.ccx_run import OverloadCase
from aicad.kits.overload.hardening import curve_of, said_of
from aicad.kits.overload.pushing import PEAK, STOPPED, WRITES, PushCase, PushSolve
from aicad.kits.solid.asked import FIRST
from aicad.kits.solid.bolted import fast
from aicad.kits.solid.kernel.running import DRAWN_AT, built_of, read_joint
from aicad.kits.solid.solid_loads import MovedFace
from aicad.kits.vibration import structure_key
from aicad.process import project_materials
from aicad.run_context import active_case
from aicad.strength.data import yield_varies

# the elements of each mesh, as shares of a stress's first, and the longest block of that one on a regular grid, in mean
# walls: as `solid.buckling` has them, whose waves a wall that folds begins with
SHARES = (1.0, 0.7, 0.5)
GRID = 7.0


def posed(decl, asked, case, share: float, *, margin: float = 1.0, gridded: float = 0.0) -> OverloadCase:
    """`case` (`solid`'s `SolidCase`) of `decl`'s one part `asked` (`AskedJoint`) as CalculiX is asked it, on a mesh of
    `share`."""
    [body] = asked.bodies
    body = body.at(case.data[0])
    free = {asked.reader.numbers(p) for p in decl.free}
    loads = tuple(replace(m, free=True) if isinstance(m, MovedFace) and (m.body, m.faces) in free else m for m in case.loads)
    mesh = body.meshed(share=share, gridded=gridded)
    return OverloadCase(mesh, fast(mesh, asked.held, asked.stops()), loads, body.e, body.nu, curve_of(decl.curve, body), margin,
                        case.rises[0], body.expansion or 0.0)


def gripped(asked, case) -> tuple:
    """The faces, `(body, face)`, that something has hold of: those held, and those moved."""
    return (*asked.held, *((m.body, f) for m in case.loads if isinstance(m, MovedFace) for f in m.faces))


def not_printed(decl, body) -> None:
    if body.layers:
        raise ModelError(f"{decl.label}: {body.name} is printed, and how a print yields across its layers is not known: hold it "
                         f"under its strength with solid.strong_ok", code="bad-check-args", source=decl.source)


def too_hot(body, case) -> str:
    """Why nothing is solved of `body` as hot as `case` has it, or ""."""
    [data] = case.data
    return data.melted and (f"{body.material} has no strength at {body.name}'s {case.rises[0] + DRAWN_AT:g}°C: its figures hold "
                            f"to {data.heat.gone}") or ""


def _varied(decl, body, profile) -> tuple:
    """How far the metal of `body` may be from what `decl` takes it as: `(low share, high share)`, () where nothing says; and
    that as an `Input`."""
    got = yield_varies(body.material, project_materials(profile), typical=bool(decl.curve))
    if got is None:
        return (), Input("varies", f"how much {body.material}'s strength varies is not known, and not in the range", "assumed", "aicad")
    low, high, source = got
    return (low, high), Input("varies", f"{body.material} may be {low:.0%} to {high:.0%} as strong as it is taken", "assumed", str(source))


def _asked(decl, asked, case, said, profile) -> PushCase:
    ways = {m.by for m in case.loads if isinstance(m, MovedFace)}
    if not ways or not any(map(any, ways)):
        return PushCase(why="no sim moves a face of the part here: given(self.clip.nose, moved=(0 * mm, 0 * mm, -3 * mm))")
    if len(ways) > 1:
        raise ModelError(f"{decl.label}: one sim moves faces of the part different ways: the force and the energy of a push are "
                         f"along one", code="bad-check-args", source=decl.source)
    [body] = asked.bodies
    not_printed(decl, body)
    if why := too_hot(body, case):
        return PushCase(why=why, code="over-strained")
    cases = []
    for share in SHARES:
        try:
            cases.append((posed(decl, asked, case, share, gridded=GRID), share))
        except MeshRefused as err:
            why = f"not solved: {err}"
    if len(cases) < 2:
        return PushCase(why=why, code="not-solved")
    piece = f", of the piece drawn ({len(asked.mirrors)} mirrors)" if asked.mirrors else ""
    ends, varies = _varied(decl, body, profile)
    first = cases[0][0]
    ends = tuple(replace(first, curve=tuple((s * end, e) for s, e in first.curve)) for end in ends)
    return PushCase(*zip(*cases), *ways, "; ".join(said) + piece,
                    (said_of(decl.curve, body), varies, *(Input("assumed", a, "assumed", "aicad") for a in body.assumed)), ends)


def push_plugin(node, decl, profile, backbone) -> PushSolve:
    """`decl`'s plugin, the view it reads added to `backbone`, one for each case, keyed by what it is made from: the
    assembly, the part's mesh, how `decl` holds it, and the case's loads."""
    scope, case = node.part.path, active_case.get()
    view = f"overload_push:{scope}:{decl.label}" + ("" if case is None else f":{case.label}")
    kept = {}

    def asked() -> tuple:
        if not kept:
            joint = read_joint(node, decl, profile, decl.label)
            kept["asked"] = joint, *joint.reader.case("", case)
        return kept["asked"]

    def digest():
        who = identity(node)
        if who is None:
            return None
        [part] = decl.parts
        return repr((view, who, backbone.digest(mesh_view(backbone, built_of(node, part), (FIRST,))), decl.said(), asked()[1:],
                     _varied(decl, asked()[0].bodies[0], profile)))

    backbone.provide(view, lambda: ({structure_key(scope): (_asked(decl, *asked(), profile), decl.label)}, {}), digest)
    return PushSolve(scope, view, decl.source)


def measure_push(node, decl, call):
    """The three figures, as this analysis' own line: a limit judges them."""
    got, key = solved(node, decl, call), structure_key(node.part.path)
    if key in got[PEAK].missing:
        code = next((i.value for i in got[PEAK].assumed if i.name == STOPPED), None)
        return check_result(node, decl, FAIL if code else PASS, got[PEAK].missing[key], code=code)
    peak = got[PEAK].values[key]
    each = (f"{f} {got[f].values[key]:.4g}{unit} ({' to '.join(f'{end:.4g}' for end in got[f].bands[key])})"
            for f, unit in zip(WRITES, ("N", "N", "J")))
    doubt = got[PEAK].doubts.get(key, "")
    said = (f"{', '.join(each)}: {got[PEAK].assumed[0].value}"
            + (f"; but {doubt}" if doubt else ""))
    return check_result(node, decl, PASS, said, np.round(peak, 4).item(), inputs=got[PEAK].assumed)


__all__ = ["gripped", "measure_push", "not_printed", "posed", "push_plugin", "too_hot"]
