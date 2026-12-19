"""M6c Task 4 fuzz (spec 2026-10-24-aicad-m6c-scale-design.md §11): random pattern assemblies (part patterns, a
pattern of sub-assemblies, a pattern of parts with children, turned and moved, some instances cut by a small pilot)
written as the plain STEP read back through OCCT and through the pure-Python counter to the same placements and the
same instance names in one order (a leaf under a shared sub-assembly by its relative name joined), alike
sub-assemblies one product (the products within the alike-class bound), an instance per body (every own body named, OCCT-081), every instance's product a body of its faces, edges and vertices
and the faces and volume of the build (no cut lost to a shared product); written twice, the same
bytes; `share_values` is idempotent and `positive_zeros` changes no number and no string. `ci` and `fuzz` profiles
(`tests/conftest.py`): `--hypothesis-profile=fuzz` for the long run."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Cut, Cylinder, Part, Pose, Tool, build, deg, mm
from aicad.fab.canon import positive_zeros, share_values
from aicad.fab.step_count import count_bytes
from aicad.kernel.faces import volume
from aicad.kernel.xcaf import plain_step, read_back, trsf_err


class Slab(Part):
    def build(self):
        self.body = Box(12 * mm, 7 * mm, 3 * mm)


class Peg(Part):
    def build(self):
        self.body = Cylinder(2 * mm, 9 * mm)


class Lug(Part):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 11 * mm)


class Holder(Part):
    """A part with children: its own body and a peg on it."""

    def build(self):
        self.body = Box(16 * mm, 10 * mm, 4 * mm)
        self.peg = Peg().at(3 * mm, 0 * mm, 4 * mm)


class Pilot(Tool):
    approach = "+z"

    def build(self):
        self.base = Cylinder(0.5 * mm, 5 * mm)


KINDS = (Slab, Peg, Lug, Holder)

coords = st.integers(-200, 200).map(float)
turns = st.sampled_from([0.0, 30.0, 45.0, 90.0, 137.5, 180.0, -90.0])
poses = st.tuples(coords, coords, coords, turns)
groups = st.tuples(st.sampled_from(KINDS), st.lists(poses, min_size=1, max_size=6))  # one part, or a pattern of it
offsets = st.tuples(st.sampled_from([-2.0, 0.0, 1.5]), st.sampled_from([-2.0, 0.0, 1.0]))


def _pose(p) -> Pose:
    x, y, z, t = p
    return Pose(x * mm, y * mm, z * mm, t * deg)


def _place(owner, name, kind, where, single):
    if single:
        x, y, z, t = where[0]
        setattr(owner, name, kind().at(x * mm, y * mm, z * mm, t * deg))
    else:
        setattr(owner, name, kind().at_each([_pose(p) for p in where]))


@st.composite
def machines(draw):
    """A root of 1-4 groups, each a part placed once or a part pattern (a Holder: a pattern of parts with children),
    maybe a pattern of a sub-assembly that holds its own groups, and a 0.5mm pilot Cut into some instances of a
    top-level Slab pattern (`cuts`: `(group, instance, offset)`, offsets from a few, so two cuts may be alike)."""
    top = [(g, draw(st.booleans())) for g in draw(st.lists(groups, min_size=1, max_size=4))]
    inner = draw(st.none() | st.tuples(st.lists(groups, min_size=1, max_size=2), st.lists(poses, min_size=1,
                                                                                          max_size=4)))
    cuts = []
    for gi, ((kind, where), single) in enumerate(top):
        if kind is Slab and not single:
            for k in range(len(where)):
                if draw(st.booleans()):
                    cuts.append((gi, k, draw(offsets)))
    return top, inner, cuts


def _assembly(spec):
    top, inner, cuts = spec

    class Sub(Assembly):
        def build(self):
            for i, (kind, where) in enumerate(inner[0]):
                _place(self, f"g{i}", kind, where, False)

    class Rand(Assembly):
        def build(self):
            for i, ((kind, where), single) in enumerate(top):
                _place(self, f"g{i}", kind, where, single)
            if inner is not None:
                self.subs = Sub().at_each([_pose(p) for p in inner[1]])
            for n, (gi, k, (dx, dy)) in enumerate(cuts):
                x, y, z, _ = top[gi][0][1][k]
                setattr(self, f"pilot{n}", Pilot().at((x + dx) * mm, (y + dy) * mm, (z + 2.5) * mm))
                setattr(self, f"cut{n}", Cut(getattr(self, f"g{gi}")[k], by=getattr(self, f"pilot{n}")))

    return Rand()


def _instances(b):
    """`(instance name, node)` of every body in `b`'s subtree: a leaf by its path, a part with children's own body
    as `<path> (own body)`; a Tool left out."""
    for c in b.children.values():
        if c.part.kind == "tool":
            continue
        if c.local_body is not None:
            yield (f"{c.part.path} (own body)" if c.children else c.part.path), c
        yield from _instances(c)


def _nodes(b):
    yield b
    for c in b.children.values():
        if c.part.kind != "tool":
            yield from _nodes(c)


def _node(b, path):
    if b.part.path == path:
        return b
    for c in b.children.values():
        found = _node(c, path)
        if found is not None:
            return found
    return None


def _topology(shape):
    from aicad.kernel.faces import edges_of, faces_of, vertices_of

    return len(faces_of(shape)), len(edges_of(shape)), len(vertices_of(shape))


def _read(path):
    """`(faces, volume)` of the STEP at `path`, read flat (`STEPControl_Reader`)."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    from OCP.IFSelect import IFSelect_RetDone
    from OCP.STEPControl import STEPControl_Reader

    from aicad.kernel.faces import faces_of

    reader = STEPControl_Reader()
    assert reader.ReadFile(str(path)) == IFSelect_RetDone
    reader.TransferRoots()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(reader.OneShape(), props)
    return len(faces_of(reader.OneShape())), props.Mass()


@given(machines())
def test_random_pattern_assemblies_read_back_to_the_same_placements_and_solids(spec):
    r = build(_assembly(spec), checks=False)
    assert r.built is not None and r.ok, str(r)
    data, stats = plain_step(r.built, r.profile)
    instances = list(_instances(r.built))
    classes = {type(b.part) for _, b in instances}

    c = count_bytes(data)
    assert sorted(c.part_instances) == sorted(name for name, _ in instances)
    assert len(c.part_instances) == stats.placed and len(c.instances) == stats.instances
    assert len(classes) <= len(c.parts) == stats.products <= len(classes) + 1 + len(spec[2])  # cuts, own bodies
    assert c.entities["MANIFOLD_SOLID_BREP"] == stats.products
    # alike sub-assemblies share a product (no cut is inside one): the root and one per sub-assembly class
    sub_classes = {type(b.part) for b in _nodes(r.built) if b.children and b is not r.built}
    assert c.entities["PRODUCT"] == stats.products + stats.assemblies <= len(c.parts) + 1 + len(sub_classes)

    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "rand.step"
        path.write_bytes(data)
        tree = read_back(path)
        by = {n.name: n for n in tree.walk()}
        faces, vol = _read(path)
    assert c.part_instances == tuple(n.name for n in tree.walk() if not n.assembly and n is not tree)  # one order
    assert faces == sum(_topology(b.local_body.shape)[0] for _, b in instances)  # no cut lost to a shared product
    assert vol == pytest.approx(sum(volume(b.local_body.shape) for _, b in instances), rel=1e-9)
    for name, b in instances:
        node = by[name]  # OCCT-081: every own body named, under its own assembly
        assert trsf_err(node.world, b.placement) < 1e-6, name
        cls, first = node.product.split(" ", 1)
        assert cls == type(b.part).__name__
        first = first.removesuffix(" (own body)")
        assert _topology(_node(r.built, first).local_body.shape) == _topology(b.local_body.shape), name

    again, _ = plain_step(r.built, r.profile)
    assert again == data
    text = data.decode("latin-1")
    assert share_values(text) == text  # idempotent: what it writes, it would write again


reals = st.floats(-1e3, 1e3, allow_nan=False).map(lambda v: f"{v:.0f}." if v == int(v) else repr(v))
numbers = st.one_of(reals, st.sampled_from(["-0.", "-0.E+000", "0.", "-0.5", "-10."]))
strings = st.text(st.sampled_from("ab-0.,;#()E+' "), max_size=12).map(lambda s: "'" + s.replace("'", "''") + "'")


def _value(token: str) -> float:
    return float(token.replace("E+000", ""))


@given(st.lists(numbers, min_size=1, max_size=8), st.lists(strings, max_size=4))
def test_positive_zeros_changes_no_number_and_no_string(nums, quoted):
    out = positive_zeros("X(" + ",".join(nums) + ")")
    got = out[2:-1].split(",")
    assert [_value(a) for a in nums] == [_value(b) for b in got]
    assert not any(b.startswith("-") and _value(b) == 0 for b in got)  # no negative zero left
    text = "Y(" + ",".join(quoted + nums) + ")"
    assert positive_zeros(text).split("'")[1::2] == text.split("'")[1::2]  # quoted text untouched
    assert positive_zeros(out) == out
