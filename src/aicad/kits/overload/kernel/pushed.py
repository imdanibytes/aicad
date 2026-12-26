"""`overload.push` read from the build: the parts meshed, finer and finer, and their loads and the faces a case moves put on each
mesh as `overload.carries_ok` puts them; `aicad.kits.overload.pushing` has CalculiX solve them."""
from dataclasses import replace

import numpy as np

from aicad.analysis.kernel.compose import solved
from aicad.analysis.kernel.mesher import MeshRefused, side_by_side
from aicad.analysis.kernel.part_mesh import view as mesh_view
from aicad.analysis.kernel.stored import identity
from aicad.checks import FAIL, PASS, Input
from aicad.core.graph import ModelError
from aicad.kernel.measure.base import check_result
from aicad.kits.overload.ccx_run import GLIDE, OverloadCase, Stuff
from aicad.kits.overload.hardening import curve_of, said_of
from aicad.kits.overload.pushing import PEAK, STOPPED, UNITS, WRITES, PushCase, PushSolve
from aicad.kits.overload.worn import Bearer
from aicad.kits.solid.asked import FIRST
from aicad.kits.solid.bears import borne
from aicad.kits.solid.bolted import fast
from aicad.kits.solid.kernel.running import DRAWN_AT, built_of, read_joint
from aicad.kits.solid.peaks import unread
from aicad.kits.solid.solid_loads import MovedFace
from aicad.kits.vibration import structure_key
from aicad.process import project_materials
from aicad.run_context import active_case
from aicad.strength.data import safety, stiffness_varies, yield_varies

# the elements of each mesh, as shares of a stress's first, and the longest block of that one on a regular grid, in mean
# walls: as `solid.buckling` has them, whose waves a wall that folds begins with
SHARES = (1.0, 0.7, 0.5)
GRID = 7.0


def posed(decl, asked, case, share: float, *, margin: float = 1.0, gridded: float = 0.0) -> OverloadCase:
    """`case` (`solid`'s `SolidCase`) of `decl`'s parts `asked` (`AskedJoint`) as CalculiX is asked it, on a mesh of `share`."""
    bodies = [b.at(data) for b, data in zip(asked.bodies, case.data)]
    free = {asked.reader.numbers(p) for p in decl.free}
    loads = tuple(replace(m, free=True) if isinstance(m, MovedFace) and (m.body, m.faces) in free else m for m in case.loads)
    mesh = side_by_side([b.meshed(share=share, gridded=gridded) for b in bodies])
    stuff = tuple(Stuff(b.e, b.nu, curve_of(decl.curve, b), rise, b.expansion or 0.0) for b, rise in zip(bodies, case.rises))
    glide = GLIDE * min(b.wall for b in bodies) if len(bodies) > 1 else 0.0
    return OverloadCase(mesh, fast(mesh, asked.held, asked.stops()), loads, stuff, margin, decl.friction, glide)


def gripped(asked, case) -> tuple:
    """The faces, `(body, face)`, that something has hold of: those held, and those moved."""
    return (*asked.held, *((m.body, f) for m in case.loads if isinstance(m, MovedFace) for f in m.faces))


def all_gripped(decl, asked, case) -> None:
    """Refuses a part that nothing holds or moves: nothing would say where it goes."""
    has = {body for body, _ in gripped(asked, case)}
    if loose := [b.name for i, b in enumerate(asked.bodies) if i not in has and len(asked.bodies) > 1]:
        raise ModelError(f"{decl.label}: nothing holds or moves {loose[0]} in \"{case.name}\", so it is free to go anywhere: name a face "
                         f"of it in held=, or move one in the sim", code="bad-check-args", source=decl.source)


def not_printed(decl, body) -> None:
    if body.layers:
        raise ModelError(f"{decl.label}: {body.name} is printed, and how a print yields across its layers is not known: hold it "
                         f"under its strength with solid.strong_ok, or, moved by a distance, with overload.push and a limit on "
                         f"push_used", code="bad-check-args", source=decl.source)


def too_hot(asked, case) -> str:
    """Why nothing is solved of a part as hot as `case` has it, or ""."""
    return next((f"{b.material} has no strength at {b.name}'s {rise + DRAWN_AT:g}°C: its figures hold to {data.heat.gone}"
                 for b, rise, data in zip(asked.bodies, case.rises, case.data) if data.melted), "")


def _varied(decl, body, profile) -> tuple:
    """How far the material of `body` may be from what `decl` takes it as: `(low share, high share)`, () where nothing says;
    and that as an `Input`. A metal's strength varies, and a print's stiffness."""
    project = project_materials(profile)
    if body.layers:
        got, what = stiffness_varies(body.material, body.process, project), "stiff"
    else:
        got, what = yield_varies(body.material, project, typical=body.name in dict(decl.curve)), "strong"
    if got is None:
        return (), Input("varies", f"how much {body.material}'s strength varies is not known, and not in the range", "assumed", "aicad")
    low, high, source = got
    return (low, high), Input("varies", f"{body.material} may be {low:.0%} to {high:.0%} as {what} as it is taken", "assumed", str(source))


def _at_end(stuff: Stuff, varied: tuple, end: int) -> Stuff:
    """`stuff` as strong, or, where it never yields, as stiff, as the `end` (0 or 1) of what it `varied` by."""
    if not varied:
        return stuff
    if not stuff.curve:
        return replace(stuff, modulus=stuff.modulus * varied[end])
    return replace(stuff, curve=tuple((s * varied[end], e) for s, e in stuff.curve))


def _bearer(asked, case, posed_: OverloadCase, profile) -> Bearer:
    bodies = [b.at(data) for b, data in zip(asked.bodies, case.data)]
    prints = tuple((b.limit, borne(b, rise + DRAWN_AT, "short", 1.0, profile).needs, *b.layers) if b.layers else None
                   for b, rise in zip(bodies, case.rises))
    return Bearer(tuple(b.name for b in bodies), tuple(b.wall for b in bodies), prints,
                  unread(posed_.mesh, bodies, None, gripped(asked, case)))


def _asked(decl, asked, case, said, profile) -> PushCase:
    ways = {m.by for m in case.loads if isinstance(m, MovedFace)}
    if not ways or not any(map(any, ways)):
        return PushCase(why="no sim moves a face of the parts here: given(self.clip.nose, moved=(0 * mm, 0 * mm, -3 * mm))")
    if len(ways) > 1:
        raise ModelError(f"{decl.label}: one sim moves faces of the parts different ways: the force and the energy of a push are "
                         f"along one", code="bad-check-args", source=decl.source)
    all_gripped(decl, asked, case)
    if why := too_hot(asked, case):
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
    varied = [_varied(decl, b, profile) for b in asked.bodies]
    first = cases[0][0]
    ends = tuple(replace(first, stuff=tuple(_at_end(of, v, end) for of, (v, _) in zip(first.stuff, varied))) for end in (0, 1)
                 if any(v for v, _ in varied))
    assumed = [i for b, (_, varies) in zip(asked.bodies, varied)
               for i in (said_of(decl.curve, b), varies, *(Input("assumed", a, "assumed", "aicad") for a in b.assumed))]
    return PushCase(*zip(*cases), *ways, "; ".join(said) + piece, tuple(assumed), ends,
                    tuple(_bearer(asked, case, one, profile) for one, _ in cases))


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
        meshes = [backbone.digest(mesh_view(backbone, built_of(node, part), (FIRST,))) for part in decl.parts]
        return repr((view, who, meshes, decl.said(), asked()[1:], [_varied(decl, b, profile) for b in asked()[0].bodies],
                     safety("short", profile).value))

    backbone.provide(view, lambda: ({structure_key(scope): (_asked(decl, *asked(), profile), decl.label)}, {}), digest)
    return PushSolve(scope, view, decl.source)


def measure_push(node, decl, call):
    """The four figures, as this analysis' own line: a limit judges them."""
    got, key = solved(node, decl, call), structure_key(node.part.path)
    if key in got[PEAK].missing:
        code = next((i.value for i in got[PEAK].assumed if i.name == STOPPED), None)
        return check_result(node, decl, FAIL if code else PASS, got[PEAK].missing[key], code=code)
    peak = got[PEAK].values[key]
    each = (f"{f} {got[f].values[key]:.4g}{unit} ({' to '.join(f'{end:.4g}' for end in got[f].bands[key])})"
            for f, unit in zip(WRITES, UNITS))
    doubt = got[PEAK].doubts.get(key, "")
    said = (f"{', '.join(each)}: {got[PEAK].assumed[0].value}; {got[PEAK].assumed[1].value}"
            + (f"; but {doubt}" if doubt else ""))
    return check_result(node, decl, PASS, said, np.round(peak, 4).item(), inputs=got[PEAK].assumed)


__all__ = ["all_gripped", "gripped", "measure_push", "not_printed", "posed", "push_plugin", "too_hot"]
