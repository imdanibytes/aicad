"""A build at a pose of its motions: `at(node, moved)`, the tree with every unit a `Moved` moves where it stands there,
nothing rebuilt, for a reader that takes a build as it is: `gap(at=)`, an animation's frame, and `render`, `measure`
and `export` with `pose=` (`at_pose`: a pose the model names, or its motions' values).

A moved unit's body, datums and placement move rigidly with it. A body its holders move apart (a belt, a cable, a
spring: `aicad.flexible`), a rolled drag chain and what is laid over one (a sheath) are re-solved there as a sweep re-solves them (`HeldBodies`); a
re-solved body's faces carry no names, being no feature's."""
from dataclasses import replace

from OCP.TopLoc import TopLoc_Location
from OCP.gp import gp_Trsf

from aicad import flexible
from aicad.checks import Declaration, RigidSweep
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built
from aicad.kernel.mass import nodes as walk
from aicad.kernel.measure.run import _yielded
from aicad.kernel.measure.static import _gap
from aicad.kernel.measure.sweep import _step_moves
from aicad.kernel.flexible_body import BandBroken
from aicad.kernel.measure.sweep_bands import _Bands
from aicad.kernel.tagged import TaggedShape, TagTable
from aicad.kernel.units import rel, units
from aicad.mechanism import Mech, motion_named
from aicad.settings import parse_quantity

BAD_POSE = "bad-pose"


class HeldBodies:
    """The held bodies below `built` (`aicad.flexible.held`), re-solved at a frame's moves by their re-solvers, as a
    sweep's band solver re-solves them (`sweep_bands._Bands`, a pose's: an open belt's length is not held), each where
    the frame moves one of its holders (`FlexibleBody.holders`), else drawn as built; each rolled body a frame rolls,
    built where its roll puts it; and each body
    laid over ones a frame re-solves (`FlexibleBody.laid_on`: a sheath), laid again on them there (issue #97: drawn as
    built, a moving clip's sheath stood where the clip is built at every frame)."""

    def __init__(self, built):
        self.labels: dict = {}
        parts = tuple(b.part for b in units(built).values() if flexible.held(b.part))
        self.decl = RigidSweep(name="pose", belts=parts, between=lambda t: (self.labels.get(t, ""), ()))
        self.bands = _Bands(built, self.decl, hold=False)
        self.holders = {name: {rel(built, h) for h in flexible.body(b).holders(self.bands, b)}
                        for name, b in self.bands.belts.items()}
        self.laid = {rel(built, n.part): n.part for n, _ in built.bodies()
                     if (body := flexible.body(n.part)) is not None and body.laid_on(n.part)}

    def shapes(self, moves: dict, label: str, t: float) -> dict:
        """`{path: shape}` of each held body whose holders `moves` moves, re-solved there, of each rolled body it
        rolls, where its roll puts it, and of each body laid over a re-solved one, laid on it there (in the world)."""
        self.labels[t] = label
        out = {}
        for name, held in self.holders.items():
            if not any(k == h or k.startswith(h + ".") or h.startswith(k + ".") for k in moves for h in held):
                continue
            try:
                unit, trsf = self.bands.placed(name, moves, ("t", t))
            except BandBroken as broke:
                raise AicadError(f"pose: {broke.message}", code=broke.code or BAD_POSE) from None
            out[name] = unit.shape if trsf is None else unit.shape.Moved(TopLoc_Location(trsf))
        for name in moves.rolls:  # a drag chain its slide rolls, where its roll puts it
            if name in self.bands.rolled:
                try:
                    unit, trsf = self.bands.placed(name, moves, ("t", t))
                except BandBroken as broke:
                    raise AicadError(f"pose: {broke.message}", code=broke.code or BAD_POSE) from None
                out[name] = unit.shape if trsf is None else unit.shape.Moved(TopLoc_Location(trsf))
        for name, part in self.laid.items():
            body = flexible.body(part)
            if any(rel(self.bands.node, m) in out for m in body.laid_on(part)):
                out[name] = body.lay_at(self.bands, part, moves, ("t", t))
        return out



def placed(built: Built, moves: dict, shapes: dict) -> Built:
    """`built` with each unit of `moves` (`_step_moves`: `{path: world trsf}`) moved, what lies below it with it, and
    each body of `shapes` (`HeldBodies.shapes`) in place of its own; a subtree nothing moves is the same object."""
    def at_(node, trsf):
        key = None if node is built else rel(built, node.part)
        trsf = moves.get(key, trsf)
        children = {name: at_(child, trsf) for name, child in node.children.items()}
        if trsf is None and key not in shapes and all(children[n] is c for n, c in node.children.items()):
            return node
        out = replace(node, children={}, whole=None)
        out = out if trsf is None else out._carried(trsf)
        if key in shapes:  # another body than was built, in its own frame too: no cache key of the built one's
            back = gp_Trsf() if out.placement is None else out.placement.Inverted()
            out = replace(out, body=TaggedShape(shapes[key], TagTable()), own=None, own_key=None, key=None,
                          local_body=TaggedShape(shapes[key].Moved(TopLoc_Location(back)), TagTable()))
        return replace(out, children=children)

    return at_(built, None)


def at(node: Built, moved) -> Built:
    """`node` at the position `moved` (a `Moved`: `slide.to(70 * mm)`, `Mech.moves(q)`)."""
    held = HeldBodies(node)
    moves = _step_moves(node, held.decl, moved.moves)
    return placed(node, moves, held.shapes(moves, moved.label, 0.0))


def at_pose(built: Built, pose: str) -> Built:
    """`built` at `pose`, as `render`, `measure` and `export` take it (`pose=`): a pose a check of the model names
    (`mech.poses_ok(names=)`: `landing_pad`, or `arm.landing_pad` where two assemblies name one alike), or motion
    ports' values (`fold=90deg,x.travel=20mm`), the rest where it is built. Refused as `bad-pose`."""
    try:
        return at(built, _stated(built, pose) if "=" in pose else _named(built, pose))
    except AicadError as err:
        raise AicadError(str(err) if str(err).startswith("pose") else f"pose {pose}: {err}", code=BAD_POSE) from None


def _stated(built, pose: str):
    values = {}
    for given in pose.split(","):
        path, _, text = (t.strip() for t in given.partition("="))
        motion, value = motion_named(built.part, path, what="pose", code=BAD_POSE), parse_quantity(text)
        if value is None:
            raise AicadError(f"pose {path}={text}: expected a length or an angle with its unit, like {path}=20mm or "
                             f"{path}=90deg", code=BAD_POSE)
        if motion in values:
            raise AicadError(f"pose {pose}: names {path} twice", code=BAD_POSE)
        values[motion] = value
    mech = Mech(built.part, tuple(values))
    return mech.moves(mech.standing(values, f"pose {pose}", None))


def _named(built, pose: str):
    found = {}
    for node in walk(built):
        where = "" if node is built else f"{rel(built, node.part)}."
        for d in _yielded(node)[0]:
            for name, moved in d.posed if isinstance(d, Declaration) else ():
                found.setdefault(where + name, moved)
    fits = [name for name in found if name == pose] or [name for name in found if name.endswith(f".{pose}")]
    if len(fits) == 1:
        return found[fits[0]]
    if fits:
        raise AicadError(f"pose {pose}: {len(fits)} assemblies name one: {', '.join(fits)}", code=BAD_POSE)
    raise AicadError(f"pose {pose}: no check names it" + (f"; the poses named are {', '.join(found)}" if found else
                     "; name poses with mech.poses_ok(self, motions, at=[...], names=[...])") +
                     ", or give a motion port's value (fold=90deg)", code=BAD_POSE)


def run_gap(node, decl, call):
    """`gap()` on `node` as placed, or at its position `at=`."""
    return _gap(node if decl.at is None else at(node, decl.at), decl)
