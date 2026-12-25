"""Masses (G2b spec §3): one reckoning for `aicad measure`'s `mass()` and for `mass(part)` and `part.mass` inside
`checks()`. Each body's volume, a filament print's less what its infill leaves out (`kernel.printed`, #332), times its
own part's material density (`aicad.process.material_of`); a member (its
`own_grams()`: a spring drawn as its coil's envelope weighs its wire, as statics reads it, GitHub #91) weighs that, at
its body's centre; a `Tool` has none, nor anything under it. A check run keeps a
`MassReader` of the evaluated tree (`CheckRun.mass`)."""
from OCP.gp import gp_Pnt

from aicad.core.graph import ModelError
from aicad.core.part_fields import optional
from aicad.core.units import require, to_mm
from aicad.core.part import PartPattern
from aicad.kernel.evaluate import Built
from aicad.kernel.faces import volume_props
from aicad.kernel.printed import matter
from aicad.process import material_of
from aicad.mechanism.member import is_member


def nodes(node: Built, *, tools: bool = True):
    """`node` and its descendants, parent first in tree order; with `tools=False` a `Tool` child and its subtree
    are left out (they carry no material)."""
    yield node
    for child in node.children.values():
        if tools or child.part.kind != "tool":
            yield from nodes(child, tools=tools)


def _matter(n: Built, profile):
    """The volume properties of what `n`'s body is made of: the whole body where its weight is given."""
    given = is_member(n.part) or optional(n.part, "weighs") is not None
    return volume_props(n.body.shape) if given else matter(n, profile)


def _density(n: Built, props, profile) -> float:
    """The g/cm³ that weighs `n`'s body (volume `props.Mass()`, mm³): its material's, or for a member (its `own_grams()`,
    `aicad.mechanism.member.MemberKind`: a spring's wire) what makes its drawn body weigh that."""
    if is_member(n.part) and props.Mass() > 0:
        return n.part.own_grams() * 1000 / props.Mass()
    return material_of(n.part, profile).density.value


def _weighed(n: Built, props, profile) -> tuple[float, tuple]:
    """`n`'s body's grams and centre of mass (world): its part's given `weighs` at its `weighs_at` (in its own axes;
    default: the body's centroid) where it has one, else its volume times its density at its centroid."""
    c = props.CentreOfMass()
    centre = (c.X(), c.Y(), c.Z())
    given = optional(n.part, "weighs")
    if given is None:
        return props.Mass() / 1000 * _density(n, props, profile), centre  # mm³ -> cm³, times g/cm³
    at = optional(n.part, "weighs_at")
    if at is not None:
        p = gp_Pnt(*(to_mm(v, "weighs_at") for v in at))
        if n.placement is not None:
            p = p.Transformed(n.placement)
        centre = (p.X(), p.Y(), p.Z())
    return require(given, "mass", "weighs").value, centre


def grams_per_cm3(n: Built, profile) -> float:
    """The density that weighs `n`'s whole body as `_weighed` does: its grams spread over its volume."""
    return _weighed(n, _matter(n, profile), profile)[0] * 1000 / volume_props(n.body.shape).Mass()


def mass_and_centre(tops, profile) -> tuple[float, tuple | None]:
    """The grams and the centre of mass (world, or None with no body) of the bodies under `tops` (evaluated nodes)."""
    total, moment = 0.0, [0.0, 0.0, 0.0]
    for top in tops:
        for n in nodes(top, tools=False):
            if n.body is None or n.part.kind == "tool":
                continue
            grams, c = _weighed(n, _matter(n, profile), profile)
            total += grams
            moment = [m + grams * x for m, x in zip(moment, c)]
    return total, (tuple(m / total for m in moment) if total else None)


def mass_inertia(tops, profile) -> tuple[float, tuple | None, tuple | None]:
    """`mass_and_centre`'s grams and centre, and the bodies' rotary inertia about that centre (3 x 3, g·mm², world
    axes): each body's own (OCCT's, about its centre of mass, per unit density) times its density, moved to the
    common centre by the parallel axis theorem (the first mode's mass points)."""
    rows = []
    for top in tops:
        for n in nodes(top, tools=False):
            if n.body is None or n.part.kind == "tool":
                continue
            props = _matter(n, profile)
            mat = props.MatrixOfInertia()
            grams, c = _weighed(n, props, profile)
            density = grams / props.Mass() if props.Mass() > 0 else 0.0  # g/mm³: a given mass spread over its body
            own = [[mat.Value(i, j) * density for j in (1, 2, 3)] for i in (1, 2, 3)]
            rows.append((grams, c, own))
    total = sum(g for g, _, _ in rows)
    if not total:
        return 0.0, None, None
    centre = [sum(g * x[i] for g, x, _ in rows) / total for i in range(3)]
    inertia = [[0.0] * 3 for _ in range(3)]
    for g, x, own in rows:
        d = [x[i] - centre[i] for i in range(3)]
        dd = sum(v * v for v in d)
        for i in range(3):
            for j in range(3):
                inertia[i][j] += own[i][j] + g * ((dd if i == j else 0.0) - d[i] * d[j])
    return total, tuple(centre), tuple(map(tuple, inertia))


class MassReader:
    """`reader(part)`: the grams of `part` (a part or a part pattern) in the evaluated tree `root`."""

    def __init__(self, root: Built, profile):
        self.root, self.profile = root, profile
        self.index = {id(n.part): n for n in nodes(root)}

    def nodes(self, part) -> list:
        if isinstance(part, PartPattern):
            return [n for p in part.instances for n in self.nodes(p)]
        node = self.index.get(id(part))
        if node is None:
            raise ModelError(f"mass({getattr(part, 'path', part)}): not a part of this build", code="bad-check-args")
        return [node]

    def measure(self, expr: str) -> dict:
        """`aicad measure`'s reply to `expr` on this build's evaluated tree: what `aicad.checks.measure` reads inside
        `checks()` (#45)."""
        from aicad.kernel.measure_expr import measure

        class _Built:  # what `measure` reads of a build: its evaluated tree and profile
            built, profile = self.root, self.profile

        return measure(_Built, expr)

    def __call__(self, part) -> float:
        return mass_and_centre(self.nodes(part), self.profile)[0]

    def centre(self, parts, frame=None) -> tuple[float, tuple | None]:
        """`(grams, centre)` of `parts` (parts or part patterns of this build, each counted once), the centre in
        `frame`'s own axes (a part of the build: `mech.stands_ok` reads a link's weight in its linkage's assembly), or
        the world's with no `frame`."""
        seen, tops = set(), []
        for p in parts:
            for n in self.nodes(p):
                if id(n) not in seen:
                    seen.add(id(n))
                    tops.append(n)
        grams, c = mass_and_centre(tops, self.profile)
        place = None if c is None or frame is None else self.nodes(frame)[0].placement
        if place is None:
            return grams, c
        from OCP.gp import gp_Pnt

        q = gp_Pnt(*c).Transformed(place.Inverted())
        return grams, (q.X(), q.Y(), q.Z())


def run_reader(node: Built, profile) -> "MassReader":
    """The check run's `MassReader` (`CheckRun.mass`), else one of `node`'s tree."""
    from aicad.check_run import current

    run = current()
    return run.mass if run is not None and run.mass is not None else MassReader(node, profile)
