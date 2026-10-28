"""The flex kit (`aicad.kits.flex`) and its checks (`aicad.kernel.flexures`) on a small mechanism: a jaw on a
parallel-leaf guide, driven sideways. It builds as one solid at rest and in a pose, its leaves bent; the declaration's
refusals; each check passes the sound guide and fails the one that breaks its rule."""
import pytest

from aicad import Length, Part, Sketch, build, mm
from aicad.core.graph import ModelError
from aicad.core.units import N
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import extent_along, is_valid, solids_of
from aicad.kits import flex
from aicad.profile import Profile

PETG = Profile(process="fdm", material="petg")


def guide(m=None, *, length=40.0, t=0.9, gap=20.0, travel=2.5, root=1.0, force=None, jaws=False):
    """A base, a jaw block held on two leaves `length` long, `gap` apart, driven along x by `travel` each way."""
    m = m or flex.Mechanism(depth=8 * mm)
    m.body("base", Sketch.rect((gap + 30) * mm, 10 * mm).at(0 * mm, -5 * mm), ground=True)
    m.body("jaw", Sketch.rect((gap + 10) * mm, 8 * mm).at(0 * mm, (length + 4) * mm))
    for k, x in enumerate((-gap / 2, gap / 2)):
        m.leaf(f"leaf{k}", "base", "jaw", start=(x * mm, 0 * mm), end=(x * mm, length * mm), t=t * mm, root=root * mm)
    m.drive("jaw", at=(0 * mm, (length + 4) * mm), along=(1, 0), travel=(-travel * mm, travel * mm), force=force)
    return m


def part(make=guide, grip=(), cycles=1e5, **kw):
    class Guide(Part):
        process = "fdm"
        material = "petg"
        travel: Length = 0 * mm

        def build(self):
            flex.make(self, make(**kw), travel=self.travel)

        def checks(self):
            yield from flex.checks(self, cycles=cycles, grip=grip)

    return Guide()


def checks(result) -> dict:
    return {c.name: c for c in result.checks}


def test_it_builds_one_solid_at_rest_and_bent_in_a_pose():
    p = part()
    built = evaluate(p)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    p = part()
    p.travel = 2.5 * mm
    built = evaluate(p)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    lo, hi = extent_along(built.body.shape, (0, 0, 0), (1, 0, 0))
    assert hi - lo == pytest.approx(50.0, abs=0.01)  # the base, still, is the widest: 50mm across
    lo, hi = extent_along(built.body.shape, (0, 0, 0), (0, 1, 0))
    assert hi < 48.0  # the jaw drawn back along the leaves (48mm at rest), as their arc does


def test_the_sound_guide_passes_every_check():
    c = checks(build(part(), PETG))
    assert set(c) == {f"flex {k}" for k in flex.KINDS}
    assert all(x.passed for x in c.values()), [x.message for x in c.values() if not x.passed]
    assert "gives up to" in c["flex drive"].message


def test_a_long_travel_overstresses_and_tires_the_leaves():
    c = checks(build(part(travel=14.0), PETG))
    assert not c["flex stress"].passed and "over the allowable" in c["flex stress"].message
    assert not c["flex fatigue"].passed


def test_a_short_life_passes_where_a_long_one_fails():
    assert checks(build(part(travel=5.0, cycles=1e4), PETG))["flex fatigue"].passed
    long = checks(build(part(travel=5.0, cycles=1e7), PETG))["flex fatigue"]
    assert long.warns == "flex-fatigue" or not long.passed  # past the data: extrapolated, said


def test_a_leaf_thinner_than_two_lines_fails_print():
    c = checks(build(part(t=0.5), PETG))["flex print"]
    assert not c.passed and "perimeters" in c.message


def test_a_leaf_of_a_part_line_warns():
    c = checks(build(part(t=1.15), PETG))["flex print"]
    assert c.passed and c.warns == "flex-layers"


def test_a_sharp_root_warns_and_counts_its_kt():
    c = checks(build(part(root=0.0, travel=1.0), PETG))["flex stress"]
    assert c.warns == "flex-root" and "Kt 2." in c.message


def test_leaves_too_close_fuse_on_the_bed():
    c = checks(build(part(gap=1.2, root=0.0), PETG))["flex print"]
    assert not c.passed and "fuse on the bed" in c.message


def test_a_drive_weaker_than_the_leaves_fails():
    c = checks(build(part(force=0.01 * N), PETG))["flex drive"]
    assert not c.passed and "over its" in c.message


def _with_stop(travel=3.0, **kw):
    """The guide with a post on a stiff leaf 2mm beside the jaw (its edge at x = 15), which it runs into."""
    m = guide(travel=travel, **kw)
    m.body("post", Sketch.rect(4 * mm, 4 * mm).at(19 * mm, 44 * mm))
    m.leaf("tie", "base", "post", start=(19 * mm, 0 * mm), end=(19 * mm, 42 * mm), t=3 * mm, root=0 * mm)
    return m


def test_a_collision_along_the_travel_fails_clearance():
    c = checks(build(part(make=_with_stop), PETG))["flex clearance"]
    assert not c.passed and "runs into" in c.message


def test_the_declaration_refuses_what_it_cannot_model():
    m = flex.Mechanism(depth=8 * mm)
    m.body("base", Sketch.rect(10 * mm, 10 * mm), ground=True)
    with pytest.raises(ModelError, match="already the ground"):
        m.body("other", Sketch.rect(10 * mm, 10 * mm), ground=True)
    m.body("arm", Sketch.rect(10 * mm, 10 * mm).at(0 * mm, 30 * mm))
    with pytest.raises(ModelError, match="too short to read as a beam"):
        m.leaf("stub", "base", "arm", start=(0 * mm, 5 * mm), end=(0 * mm, 9 * mm), t=1 * mm)
    with pytest.raises(ModelError, match="not a body"):
        m.leaf("x", "base", "nothing", start=(0 * mm, 5 * mm), end=(0 * mm, 25 * mm), t=1 * mm)
    with pytest.raises(ModelError, match="cannot move"):
        m.drive("base", at=(0 * mm, 0 * mm), along=(1, 0), travel=(-1 * mm, 1 * mm))
    with pytest.raises(ModelError, match="from at most 0"):
        m.drive("arm", at=(0 * mm, 0 * mm), along=(1, 0), travel=(1 * mm, 2 * mm))
    m.drive("arm", at=(0 * mm, 30 * mm), along=(1, 0), travel=(-1 * mm, 1 * mm))
    m.leaf("ok", "base", "arm", start=(0 * mm, 5 * mm), end=(0 * mm, 25 * mm), t=1 * mm)
    m.body("loose", Sketch.rect(10 * mm, 10 * mm).at(40 * mm, 0 * mm))
    with pytest.raises(ModelError, match="joined to the ground by no leaf"):
        m.freeze()
    with pytest.raises(ModelError, match=r"\.at\(x, y, turn=\) only"):
        m.body("lifted", Sketch.rect(1 * mm, 1 * mm).at(0 * mm, 0 * mm, 2 * mm))


def test_make_refuses_a_travel_outside_the_drive():
    p = part()
    p.travel = 5 * mm
    result = build(p, PETG)
    assert result.built is None and any("outside the drive's travel" in d.message for d in result.diagnostics)


def test_the_leaf_outline_closes_and_bends_with_its_nodes():
    x = flex.FlexLeaf("l", "a", "b", (0.0, 0.0), (0.0, 30.0), 1.0, 1.0)
    steps = flex.leaf_outline(x, (0, 0, 0), (0, 0, 0))
    assert steps[0][0] == "start" and [s[0] for s in steps].count("arc") == 4
    first, last = steps[0][1], steps[-1][1]
    assert first[1] == last[1] == -flex.EMBED  # both ends of the path on the line EMBED inside body a
    assert first[0] == pytest.approx(-last[0])
