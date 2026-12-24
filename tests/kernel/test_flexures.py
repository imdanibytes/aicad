"""The flex kit (`aicad.kits.flex`) and its checks (`aicad.kits.flex.kernel.flexures`) on a small mechanism: a jaw on a
parallel-leaf guide, driven sideways. It builds as one solid at rest and in a pose, its leaves bent; the declaration's
refusals; each check passes the sound guide and fails the one that breaks its rule."""
import pytest

from aicad import Length, Part, Sketch, build, deg, mm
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


def test_a_hot_guide_is_rated_at_its_temperature():
    """#287: the leaves were rated at the room's strength whatever the part's `service_temp`."""
    p = part()
    type(p).service_temp = 60
    c = checks(build(p, PETG))
    assert not c["flex stress"].passed and "k_temp" in c["flex stress"].message, c["flex stress"].message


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


# --- round two: a crank, a load, a hard stop, a taper, notch hinges ------------------------------------------------


def _driven(kind, **kw):
    """The guide driven by a crank (its pin in a slot of the jaw along y, so the pin's swing across moves it) or a
    load, or the plain guide with a hard stop, a tapered pair of leaves or a notch hinge to a tab."""
    m = flex.Mechanism(depth=8 * mm)
    t = kw.get("t", 0.9 * mm)
    m.body("base", Sketch.rect(50 * mm, 10 * mm).at(0 * mm, -5 * mm), ground=True)
    m.body("jaw", Sketch.rect(30 * mm, 8 * mm).at(0 * mm, 44 * mm))
    for k, x in enumerate((-10, 10)):
        m.leaf(f"leaf{k}", "base", "jaw", start=(x * mm, 0 * mm), end=(x * mm, 40 * mm), t=t)
    if kind == "crank":
        m.crank("jaw", centre=(0 * mm, 54 * mm), pin=(0 * mm, 44 * mm), slot=(0, 1), turn=(-12 * deg, 12 * deg),
                torque=kw.get("torque"))
    elif kind == "load":
        m.drive("jaw", at=(0 * mm, 44 * mm), along=(1, 0), load=(-0.3 * N, 0.3 * N))
    else:
        m.drive("jaw", at=(0 * mm, 44 * mm), along=(1, 0), travel=(-2.5 * mm, 2.5 * mm))
    if kind == "stop":  # a post on a stiff leaf beside the jaw, its edge 2mm off: the jaw bottoms on it
        m.body("post", Sketch.rect(4 * mm, 8 * mm).at(19 * mm, 44 * mm))
        m.leaf("tie", "base", "post", start=(19 * mm, 0 * mm), end=(19 * mm, 40 * mm), t=3.15 * mm,
               root=0 * mm)
        m.stop("bump", "jaw", at=(15 * mm, 44 * mm), along=(1, 0), gap=kw.get("gap", 2.0) * mm, against="post")
    if kind in ("circular", "elliptical"):
        r = 4 * mm if kind == "circular" else (6 * mm, 3 * mm)
        length = 8 if kind == "circular" else 12
        m.body("tab", Sketch.rect(10 * mm, 10 * mm).at(0 * mm, (48 + length + 5) * mm))
        m.notch("hinge", "jaw", "tab", at=(0 * mm, (48 + length / 2) * mm), along=(0, 1), t=0.9 * mm, r=r, shape=kind)
    return m


def posed(kind, pose=None, **kw):
    from aicad import Angle, Force

    class Driven(Part):
        process = "fdm"
        material = "petg"
        travel: Length = 0 * mm
        turn: Angle = 0 * deg
        push: Force = 0 * N

        def build(self):
            flex.make(self, _driven(kind, **kw), pose={"crank": self.turn, "load": self.push}.get(kind, self.travel))

        def checks(self):
            yield from flex.checks(self, cycles=1e4)

    p = Driven()
    if pose is not None:
        setattr(p, {"crank": "turn", "load": "push"}.get(kind, "travel"), pose)
    return p


@pytest.mark.parametrize("kind, pose", [("crank", 12.0), ("load", 0.3), ("stop", 2.5), ("taper", 2.5),
                                        ("circular", 2.5), ("elliptical", -2.5)])
def test_each_new_piece_builds_one_solid_at_rest_and_posed(kind, pose):
    unit = {"crank": deg, "load": N}.get(kind, mm)
    kw = {"t": (1.35 * mm, 0.9 * mm)} if kind == "taper" else {}
    for p in (posed(kind, **kw), posed(kind, pose * unit, **kw)):
        built = evaluate(p)
        assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1


def test_a_cranks_torque_is_checked_against_its_own():
    ok = checks(build(posed("crank"), PETG))
    assert all(c.passed for c in ok.values()), [c.message for c in ok.values() if not c.passed]
    assert "the crank gives up to" in ok["flex drive"].message and "N·m at" in ok["flex drive"].message
    weak = checks(build(posed("crank", torque=0.001 * N * (1000 * mm)), PETG))["flex drive"]
    assert not weak.passed and "over its 0.001N·m" in weak.message


def test_a_load_drive_reports_the_travel_it_reaches():
    c = checks(build(posed("load"), PETG))["flex drive"]
    assert c.passed and "the load gives -0.3N to 0.3N" in c.message and "at +0.3N" in c.message
    built = evaluate(posed("load", 0.3 * N))
    probes = {p.name: p.value for p in flex.probes(built.part)}
    moved = probes["drive travel"]
    assert 0 < moved < 2.5 and probes["drive force"] == pytest.approx(0.3)
    assert f"{moved:+.3g}mm at +0.3N" in c.message  # the check and the probe read the same solve


def test_a_hard_stop_closes_by_design_and_its_force_is_reported():
    c = checks(build(posed("stop"), PETG))
    assert c["flex clearance"].passed, c["flex clearance"].message
    assert "touching by design: jaw on post (stop bump)" in c["flex clearance"].message
    assert "stop bump closes, pressing up to" in c["flex drive"].message
    probes = {p.name: p.value for p in flex.probes(evaluate(posed("stop", 2.5 * mm)).part)}
    assert probes["bump force"] > 0 and probes["drive force"] > 0
    assert {p.name: p.value for p in flex.probes(evaluate(posed("stop", 1.0 * mm)).part)}["bump force"] == 0


def test_a_stop_whose_gap_is_not_its_pieces_fails_clearance():
    c = checks(build(posed("stop", gap=1.5), PETG))["flex clearance"]
    assert not c.passed and "is not its pieces' gap" in c.message


def test_a_taper_prints_by_its_thinnest_and_buckles_by_it():
    c = checks(build(posed("taper", t=(1.35 * mm, 0.9 * mm)), PETG))
    assert c["flex print"].passed and c["flex buckling"].passed
    assert "its thinnest section" in c["flex buckling"].message
    thin = checks(build(posed("taper", t=(1.35 * mm, 0.5 * mm)), PETG))["flex print"]
    assert not thin.passed and "0.5mm thick at its thinnest" in thin.message
    leaf = flex.design_of(evaluate(posed("taper", t=(1.35 * mm, 0.9 * mm))).part).leaf("leaf0")
    assert leaf.thinnest == 0.9 and leaf.end_t == 1.35 and leaf.thickness(0.25) == pytest.approx(1.125)


@pytest.mark.parametrize("kind", ["circular", "elliptical"])
def test_a_notch_reads_its_kt_and_is_drawn_with_its_arcs(kind):
    from aicad.kits.flex import flex_rules as rules

    c = checks(build(posed(kind), PETG))
    article = "an" if kind == "elliptical" else "a"
    assert c["flex stress"].passed and f"{article} {kind} notch" in c["flex stress"].message
    notch = flex.design_of(evaluate(posed(kind)).part).leaf("hinge")
    rho = 4.0 if kind == "circular" else 12.0
    assert notch.kt == pytest.approx(rules.kt_notch(0.9, rho)) and notch.kts() == (notch.kt,) * 13
    kinds = [s[0] for s in flex.leaf_outline(notch, (0, 0, 0), (0, 0, 0))]
    if kind == "circular":  # at rest, its sides are the notch's own arcs, two quarter circles each
        assert kinds.count("arc") == 4 and "spline" not in kinds
    else:
        assert kinds.count("spline") == 2
    assert notch.end_t == pytest.approx(8.9 if kind == "circular" else 6.9)


def test_the_round_two_declarations_refuse_what_they_cannot_model():
    m = flex.Mechanism(depth=8 * mm)
    m.body("base", Sketch.rect(10 * mm, 10 * mm), ground=True)
    m.body("arm", Sketch.rect(10 * mm, 10 * mm).at(0 * mm, 30 * mm))
    with pytest.raises(ModelError, match="pin is on its centre"):
        m.crank("arm", centre=(0 * mm, 30 * mm), pin=(0 * mm, 30 * mm), turn=(-5 * deg, 5 * deg))
    with pytest.raises(ModelError, match="within 90deg"):
        m.crank("arm", centre=(0 * mm, 20 * mm), pin=(0 * mm, 30 * mm), turn=(-95 * deg, 5 * deg))
    with pytest.raises(ModelError, match="one of them"):
        m.drive("arm", at=(0 * mm, 30 * mm), along=(1, 0), travel=(-1 * mm, 1 * mm), load=(-1 * N, 1 * N))
    with pytest.raises(ModelError, match="leave force= out"):
        m.drive("arm", at=(0 * mm, 30 * mm), along=(1, 0), load=(-1 * N, 1 * N), force=2 * N)
    with pytest.raises(ModelError, match="the ground: it cannot move"):
        m.guide("base", at=(0 * mm, 0 * mm), along=(0, 1))
    with pytest.raises(ModelError, match="gap must be positive"):
        m.stop("s", "arm", at=(0 * mm, 30 * mm), along=(1, 0), gap=0 * mm)
    with pytest.raises(ModelError, match="shape='elliptical'"):
        m.notch("n", "base", "arm", at=(0 * mm, 15 * mm), along=(0, 1), t=1 * mm, r=(5 * mm, 3 * mm))
    with pytest.raises(ModelError, match="under its 1mm neck"):
        m.notch("n", "base", "arm", at=(0 * mm, 15 * mm), along=(0, 1), t=1 * mm, r=0.5 * mm)
    m.crank("arm", centre=(0 * mm, 40 * mm), pin=(0 * mm, 30 * mm), turn=(-5 * deg, 5 * deg))
    with pytest.raises(ModelError, match="already has its drive"):
        m.drive("arm", at=(0 * mm, 30 * mm), along=(1, 0), travel=(-1 * mm, 1 * mm))


def test_make_refuses_a_pose_of_the_wrong_kind():
    class Wrong(Part):
        process = "fdm"
        material = "petg"

        def build(self):
            flex.make(self, _driven("crank"), pose=2 * mm)

    result = build(Wrong(), PETG)
    assert result.built is None
    assert any("is an Angle for this mechanism's crank" in d.message for d in result.diagnostics)


def test_every_check_of_a_metal_or_a_material_with_no_data_gives_a_verdict():
    """A metal has no fatigue figures of its own here and the `default` material no stiffness: each check says so,
    none fails to measure (#158)."""
    def ask(material, process, profile):
        p = part()
        type(p).material, type(p).process = material, process
        return checks(build(p, profile))

    metal = ask("aluminium_6061", "cnc", Profile(process="cnc", material="aluminium_6061"))
    assert not [c.message for c in metal.values() if "failed to measure" in c.message]
    assert "its life is not checked" in metal["flex fatigue"].message, metal["flex fatigue"].message
    bare = ask(None, None, Profile())
    solved = [c for name, c in bare.items() if name.startswith("flex") and name != "flex print"]
    assert solved and all("no stiffness or strength for" in c.message for c in solved), [c.message for c in solved]
