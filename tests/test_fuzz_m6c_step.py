"""M6c Task 4 fuzz (spec 2026-10-24-aicad-m6c-scale-design.md §11): random pattern assemblies (part patterns, a
pattern of sub-assemblies, turned and moved) written as the plain STEP read back through OCCT and through the
pure-Python counter to the same placements, one product per class and an instance per leaf; written twice, the same
bytes; `share_values` is idempotent and `positive_zeros` changes no number and no string. `ci` and `fuzz` profiles
(`tests/conftest.py`): `--hypothesis-profile=fuzz` for the long run."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Cylinder, Part, Pose, build, deg, mm
from aicad.fab.canon import positive_zeros, share_values
from aicad.fab.step_count import count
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


KINDS = (Slab, Peg, Lug)

coords = st.integers(-200, 200).map(float)
turns = st.sampled_from([0.0, 30.0, 45.0, 90.0, 137.5, 180.0, -90.0])
poses = st.tuples(coords, coords, coords, turns)
groups = st.tuples(st.sampled_from(KINDS), st.lists(poses, min_size=1, max_size=6))  # one part, or a pattern of it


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
    """A root of 1-4 groups, each a part placed once or a part pattern, and maybe a pattern of a sub-assembly that
    holds its own groups."""
    top = [(g, draw(st.booleans())) for g in draw(st.lists(groups, min_size=1, max_size=4))]
    inner = draw(st.none() | st.tuples(st.lists(groups, min_size=1, max_size=2), st.lists(poses, min_size=1,
                                                                                          max_size=4)))
    return top, inner


def _assembly(spec):
    top, inner = spec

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

    return Rand()


def _leaves(b):
    for c in b.children.values():
        if c.children:
            yield from _leaves(c)
        elif c.local_body is not None:
            yield c


@given(machines())
def test_random_pattern_assemblies_read_back_to_the_same_placements_and_solids(spec):
    r = build(_assembly(spec), checks=False)
    assert r.built is not None, str(r)
    data, stats = plain_step(r.built, r.profile)
    leaves = list(_leaves(r.built))
    classes = {type(b.part) for b in leaves}

    c = count(data.decode("latin-1"))
    assert len(c.part_instances) == len(leaves) == stats.instances - (stats.assemblies - 1)
    assert len(c.parts) == stats.products == len(classes)  # one product per class: congruent bodies share
    assert c.entities["MANIFOLD_SOLID_BREP"] == len(classes)

    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "rand.step"
        path.write_bytes(data)
        by = {n.name: n for n in read_back(path).walk()}
    for b in leaves:
        node = by[b.part.path]
        assert node.product.startswith(type(b.part).__name__ + " ")
        assert trsf_err(node.world, b.placement) < 1e-6, b.part.path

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
