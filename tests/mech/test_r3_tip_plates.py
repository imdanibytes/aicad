"""R3 Task 4 (spec §1): plates on `tip_ok`'s loop as Ritz superelements (`aicad.structure.kernel.plate_measured`). The router's five
flat plates (the base, the left upright, X's motor plate, X's and Y's moving plates) are superelements, their terms
"derived" with the model's words (degree, outline, patches, the boss's cap); its four foot brackets (angles) fail the
gate and keep R2's band, saying why. A rebuild reads the condensed plate from the solve store (no condensation); a
stage whose moving plate has holes reads softer than the same stage's plate without; a refusal falls back, a broken
invariant does not."""
import shutil
from pathlib import Path

import numpy as np
import pytest

from aicad import build_file
from aicad.structure.kernel import plate_measured as kp
from aicad.structure.kernel import stiffness_measured as tip
from aicad.structure.kernel import stiffness_loops
from aicad.structure.kernel import stiffness_loops as tip_loops  # where the loop's shapes are read
from aicad.structure import plates as sp
from aicad.structure.frame import BeamFrame, Tie
from aicad.structure.frame_linear import Linear
from tests.mech.test_fuzz_r3_tip_plates import _plate as box_plate
from tests.mech.test_fuzz_r3_tip_plates import _screw
from tests.mech.test_r2_tip_loop import IGNORE, ROUTER, STAGE

PLATES = ("base", "left", "x.mplate", "x.plate", "y.plate")
BRACKETS = ("brackets_l[0]", "brackets_l[1]", "brackets_r[0]", "brackets_r[1]")

HOLED = STAGE.replace("__main_part__ = TipStage", '''

class WideStage(TipStage):
    """The stage with a 260 x 220mm moving plate: wide enough over its boss to pass the plate gate (the stage's own
    150 x 145, its boss's sides 27% of its flat area, does not: R2's band, said so)."""

    plate_len: Length = 260 * mm
    plate_width: Length = 220 * mm


class HoledStage(WideStage):
    """The wide stage, its moving plate with four Ø24 holes through it over its rails (the access holes)."""

    def make_plate(self):
        from lib.stage import Plate
        return Plate(length=self.plate_len, width=self.plate_width, cs=self.cs, rail_y=self.rail_y, access=24 * mm)


__main_part__ = TipStage''')


@pytest.fixture(scope="module")
def router(tmp_path_factory):
    """The router's wood check, its loop and its readings (and the loads they read)."""
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    got = {}
    real_shape, real_solve = tip_loops._shape, tip.solve_loop

    def shape(node, decl, profile):
        got["loop"] = real_shape(node, decl, profile)
        return got["loop"]

    def solve(node, loop, decl):
        got["readings"], got["forces"] = real_solve(node, loop, decl), [f for _, _, f in decl.loads]
        return got["readings"]

    tip_loops._shape, tip.solve_loop = shape, solve
    try:
        [c] = [c for c in build_file("parts/router.py", root=root, only=["tip_ok wood"]).checks
               if c.name == "tip_ok wood"]
    finally:
        tip_loops._shape, tip.solve_loop = real_shape, real_solve
    return c, got["loop"], got["readings"], got["forces"]


def _project(tmp_path_factory, name):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp(name) / "router", ignore=IGNORE))
    (root / "parts" / "tipstage.py").write_text(HOLED)
    return root


def test_the_routers_flat_plates_are_superelements(router):
    check, loop, _, _ = router
    for key in PLATES:
        term = loop.terms[key]
        assert term.plate is not None and term.cls == "plate" and term.kind == "derived" and not term.beams, key
        assert term.model.startswith(f"{key}: aluminium_6061, a plate superelement (Ritz, degree {sp.DEGREE}, a "), \
            term.model
        assert " patches (" in term.model and "bent about its mid-plane" in term.model, term.model
        assert term.plate.super in loop.frame.supers and term.plate.stored in (True, False)
    assert [key for key, _ in loop.plates] == sorted(PLATES, key=lambda k: loop.terms[k].plate.index)
    # the moving plates' 50mm bosses are capped at 2·t, said so; the base's 8 M5 into Y's bed held rigidly
    for key in ("x.plate", "y.plate"):
        assert "its thickness capped at 2·t (24mm) over " in loop.terms[key].model, loop.terms[key].model
    assert ("(1 held rigid at its screw centres at the stiff end (a clamped washer may be stiffer), the rest mean)"
            in loop.terms["base"].model), loop.terms["base"].model
    # a straddle may turn on them: their two couplings differ
    assert all(loop.terms[k].uncertain for k in PLATES)
    # the record says it, a plate's ranked line too
    words = {i.name: i.value for i in check.inputs}
    assert any(name.endswith(": base") and "(derived): base: aluminium_6061, a plate superelement" in value
               for name, value in words.items()), words
    assert "left: aluminium_6061, a plate (Ritz, its patches rigid at their screw centres to mean) (derived)" in \
        check.message, check.message


def test_the_foot_brackets_fall_back_to_r2s_band_saying_why(router):
    _, loop, _, _ = router
    for key in BRACKETS:
        term = loop.terms[key]
        assert term.plate is None and term.band is not None and term.beams and term.cls == "plate", key
        assert ("; not a superelement (its two largest flat faces cover 41% of its flat area, under 80%: an angle or "
                "a folded part, not one plate") in term.model, term.model
        assert term.short.endswith("(not a superelement)"), term.short


def test_a_superelements_energy_is_its_terms_share(router):
    """The shares sum to the tip's work with the superelements in: at every pose, band end and direction, the terms'
    energies (the plates' among them) sum to ½F·δ (the load on the tip against the work), and every plate has a
    share."""
    check, _, readings, forces = router
    read = [r for r in readings if not r.free]
    assert read
    for r in read:  # to the loop's rounding: R2's loop (no superelement) reads up to 8.9e-7, this one 1.9e-6
        assert sum(r.energy.values()) == pytest.approx(0.5 * forces[r.direction] * r.delta, rel=1e-5), r
    centre = [r for r in read if r.end == "centre"]
    for key in PLATES:
        assert all(r.energy.get(key, 0.0) > 0 for r in centre), key
    ranked = {i.name.split(": ", 1)[1] for i in check.inputs if i.name.startswith("along ") and ": " in i.name}
    assert set(PLATES) <= ranked, ranked


def test_a_rebuild_reads_the_plate_from_the_store(tmp_path_factory, monkeypatch):
    """Two fresh copies of one project (no check cache between them), one solve store: the first condenses the
    stage's moving plate, the second reads it back, condensing nothing, and reads the same."""
    monkeypatch.setenv("AICAD_CACHE_DIR", str(tmp_path_factory.mktemp("store")))
    calls = []
    real = sp.condense
    monkeypatch.setattr(sp, "condense", lambda *a, **k: calls.append(a[2]) or real(*a, **k))
    got = []
    real_solve = tip.solve_loop
    monkeypatch.setattr(tip, "solve_loop", lambda node, loop, decl: got.append((loop, real_solve(node, loop, decl)))
                        or got[-1][1])
    first = build_file("parts/tipstage.py:WideStage", root=_project(tmp_path_factory, "a"), only=["tip_ok"])
    assert calls and set(calls) <= {"stiff", "soft"}, calls
    n = len(calls)
    second = build_file("parts/tipstage.py:WideStage", root=_project(tmp_path_factory, "b"), only=["tip_ok"])
    assert len(calls) == n, calls  # no condensation on the rebuild
    (loop1, r1), (loop2, r2) = got
    assert loop1.terms["plate"].plate is not None and not loop1.terms["plate"].plate.stored
    assert loop2.terms["plate"].plate.stored
    assert [r.delta for r in r1] == [r.delta for r in r2]
    assert [c.message for c in first.checks if c.name.startswith("tip_ok")] == \
        [c.message for c in second.checks if c.name.startswith("tip_ok")]


def test_a_holed_plate_reads_softer_than_the_same_plate_unholed(tmp_path_factory, monkeypatch):
    got = []
    real = tip.solve_loop
    monkeypatch.setattr(tip, "solve_loop", lambda node, loop, decl: got.append((loop, real(node, loop, decl)))
                        or got[-1][1])
    root = _project(tmp_path_factory, "h")
    build_file("parts/tipstage.py:WideStage", root=root, only=["tip_ok"])
    build_file("parts/tipstage.py:HoledStage", root=root, only=["tip_ok"])
    (plain, a), (holed, b) = got
    # its 16 carriage screws' clearance holes, then the four access holes too
    assert plain.terms["plate"].plate.geometry.holes == 16 and holed.terms["plate"].plate.geometry.holes == 20
    assert "a 260 x 220 x 12mm outline with 20 holes" in holed.terms["plate"].model, holed.terms["plate"].model
    for end in ("stiff", "soft"):
        worst = [max(r.energy.get("plate", 0.0) for r in rs if r.end == end and r.direction == c)
                 for rs in (a, b) for c in range(3)]
        assert all(h > p for p, h in zip(worst[:3], worst[3:])), (end, worst)


def test_a_refusal_falls_back_and_a_broken_invariant_does_not(router, monkeypatch):
    """`_plate`: a `PlateError` is R2's band with its words; a `PlateInvariant` is a bug and propagates."""
    import numpy as np

    from aicad.structure.kernel import plate_measured as kp
    from aicad.structure.data import material

    _, loop, _, _ = router
    pm = loop.terms["left"].plate
    b, sources = pm.built, [(p, kp.PlateAttachment("point")) for p, _ in pm.points]
    data, axis = material("aluminium_6061"), np.array((0.0, 0.0, 1.0))

    def refuse(*a, **k):
        raise kp.KernelPlateError("patch 1 lies outside the plate: why")

    monkeypatch.setattr(kp, "plate_member", refuse)
    assert stiffness_loops._plate(b, data, (0.0, 1.0), axis, 69000.0, sources, "left") == \
        (None, "patch 1 lies outside the plate: why")

    def broken(*a, **k):
        raise sp.PlateInvariant("seven free motions")

    monkeypatch.setattr(kp, "plate_member", broken)
    with pytest.raises(sp.PlateInvariant):
        stiffness_loops._plate(b, data, (0.0, 1.0), axis, 69000.0, sources, "left")


def test_the_box_and_the_slices_read_the_routers_members_alike(tmp_path_factory, monkeypatch):
    """Review fix 5: whether a member would be banded as a plate is read from its box (`tip._box_reads_plate`); on
    every router member that passes the faces' half of the gate, R2's slices read it the same (built here with no
    superelement, `_plate` refusing every one after reading the box)."""
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("box") / "router", ignore=IGNORE))
    box = {}
    loops = []

    def plate(b, data, reduction, axis, e, sources, u):
        try:
            n, t, _, _ = kp.faces(b)
        except sp.PlateError:
            return None, ""
        if getattr(type(b.part), "catalog_section", None) is None:
            box[u] = stiffness_loops._box_reads_plate(b, n, t, axis)[0]
        return None, ""

    real = tip_loops._shape
    monkeypatch.setattr(tip_loops, "_plate", plate)
    monkeypatch.setattr(tip_loops, "_shape", lambda node, decl, profile: loops.append(real(node, decl, profile))
                        or loops[-1])
    build_file("parts/router.py", root=root, only=["tip_ok wood"])
    terms = loops[0].terms
    assert set(PLATES) <= set(box), box
    slices = {u: terms[u].cls == "plate" for u in box}
    assert box == slices, (box, slices)


# --- the kernel's half on small plates (review fix 9) ---------------------------------------------------------------


def _group(x, y, z, r=10.0, n=3):
    return tuple(_screw((x + r * np.cos(2 * np.pi * i / n), y + r * np.sin(2 * np.pi * i / n), z)) for i in range(n))


def test_a_footprint_in_a_bore_grows_until_three_points_off_one_line_hold():
    """A point over a Ø40 bore: the 8mm ring lies in the hole, so it doubles (16, then 32mm) until three of its
    points are on the plate; one over plain plate keeps the 8mm ring and its foot."""
    geom = kp.gate(box_plate(200.0, 160.0, 6.0, [(0.0, 0.0, 20.0)], False))
    span = 2 * np.hypot(100.0, 80.0)
    plain = kp._footprint(geom, span, np.array((60.0, 40.0, -3.0)))
    assert len(plain) == sp.RING + 1
    assert np.allclose(np.linalg.norm(plain[1:, :2] - (60.0, 40.0), axis=1), kp.FOOTPRINT)
    bore = kp._footprint(geom, span, np.array((0.0, 0.0, -3.0)))
    radii = np.linalg.norm(bore[:, :2], axis=1)
    assert len(bore) == sp.RING and np.allclose(radii, 4 * kp.FOOTPRINT), radii  # 32mm: past the 20mm radius
    with pytest.raises(kp.KernelPlateError, match="in a hole wider than half its span"):
        kp._footprint(kp.gate(box_plate(200.0, 160.0, 6.0, [(0.0, 0.0, 70.0)], False)), span,
                      np.array((0.0, 0.0, -3.0)))


def test_a_rail_holds_its_screws_near_the_carriage_and_at_least_four():
    """A rail's screws every 20mm: those within `RAIL_NEAR` (45mm) of the carriage's place in the plate's plane hold
    it there (five); past the rail's end, where fewer than `RAIL_MIN` are, the nearest four."""
    geom = kp.gate(box_plate(300.0, 120.0, 8.0, [], False))
    span = 2 * np.hypot(150.0, 60.0)
    rail = kp.PlateAttachment("rail", tuple(_screw((x, 30.0, -4.0)) for x in np.arange(-120.0, 121.0, 20.0)), "the rail")
    mid, _ = kp._patch(geom, span, np.array((0.0, 30.0, -20.0)), [rail])
    assert mid.kind == "mean" and sorted(mid.points[:, 0]) == [-40.0, -20.0, 0.0, 20.0, 40.0]
    end, _ = kp._patch(geom, span, np.array((140.0, 30.0, -20.0)), [rail])
    assert sorted(end.points[:, 0]) == [60.0, 80.0, 100.0, 120.0]


def test_riders_on_one_patch_ride_on_a_rigid_arm_and_a_store_round_trip_reads_the_same(monkeypatch, tmp_path):
    """Two nodes on the very same screws (a nut at two poses) are one patch: the second rides on the first by a rigid
    arm, the superelement over the masters only. A second `plate_member` on the same plate reads its Ks from the
    store (no condensation), equal to the first's."""
    monkeypatch.setenv("AICAD_CACHE_DIR", str(tmp_path))
    part = box_plate(200.0, 160.0, 6.0, [], False)
    nut = kp.PlateAttachment("screws", _group(40.0, 20.0, -3.0), "the nut")
    attach = [(np.array((-60.0, -40.0, -3.0)), kp.PlateAttachment("joint", _group(-60.0, -40.0, -3.0), "a joint")),
              (np.array((40.0, 20.0, -10.0)), nut), (np.array((40.0, 20.0, -30.0)), nut)]
    before = dict(kp.spent)
    first = kp.plate_member(part, attach, 69000.0, 0.33, "plate")
    assert not first.stored and kp.spent["condensations"] == before["condensations"] + 2  # its stiff and soft ends
    assert kp.spent["seconds"] > before["seconds"]
    assert len(first.patches) == 2 and [m is None for _, m in first.points] == [True, True, False]
    frame = BeamFrame()
    first.place(frame)
    arms = [t for t in frame.ties if t.tag == ("arm", "plate")]
    assert len(arms) == 1 and len(first.super.nodes) == 2
    assert (arms[0].i, arms[0].j) == (first.nodes[kp._key(attach[1][0])], first.nodes[kp._key(attach[2][0])])
    ground = frame.node((-60.0, -40.0, -40.0))
    frame.ties.append(Tie(ground, first.super.nodes[0], arm=True, tag="ground"))
    F = np.array((0.0, 0.0, 10.0, 0.0, 0.0, 0.0))
    rider = first.nodes[kp._key(attach[2][0])]
    sol = Linear(frame, {ground: range(6)}).solve([{rider: F}], supers=[first.k("stiff")])
    assert float(F @ sol.u[0][rider]) > 0 and sol.super_energy[0].sum() == pytest.approx(sol.work[0], rel=1e-6)
    n = kp.spent["condensations"]
    second = kp.plate_member(part, attach, 69000.0, 0.33, "plate")
    assert second.stored and kp.spent["condensations"] == n
    assert np.array_equal(second.stiff, first.stiff) and np.array_equal(second.soft, first.soft)
    assert second.rigid == first.rigid == (0,)


def test_the_centre_is_the_middle_of_the_two_ends_compliance():
    """Review fix 4: the centre's compliance is the two ends' mean on the motions that strain it; its null space the
    six rigid motions still; between the two ends."""
    part = box_plate(200.0, 160.0, 6.0, [], False)
    attach = [(np.array((-60.0, -40.0, -3.0)), kp.PlateAttachment("joint", _group(-60.0, -40.0, -3.0), "a")),
              (np.array((50.0, 30.0, -3.0)), kp.PlateAttachment("joint", _group(50.0, 30.0, -3.0, n=4), "b")),
              (np.array((60.0, -50.0, -3.0)), kp.PlateAttachment("point", (), "the tip"))]
    pm = kp.plate_member(part, attach, 69000.0, 0.33, "plate")
    nodes = np.array([q.node_point for q in pm.patches])
    q, _ = np.linalg.qr(sp._rigid(nodes), mode="complete")
    rigid, p = q[:, :6], q[:, 6:]
    c = pm.centre
    assert np.linalg.norm(c @ rigid) < 1e-12 * np.linalg.norm(c)
    inv = lambda k: np.linalg.inv(p.T @ k @ p)
    assert np.allclose(inv(c), (inv(pm.stiff) + inv(pm.soft)) / 2, rtol=1e-8, atol=1e-12 * np.abs(inv(pm.soft)).max())
    scale = np.linalg.norm(p.T @ pm.stiff @ p)
    assert np.linalg.eigvalsh(p.T @ (pm.stiff - c) @ p).min() > -1e-9 * scale
    assert np.linalg.eigvalsh(p.T @ (c - pm.soft) @ p).min() > -1e-9 * scale


def test_a_bounded_joint_reads_a_plates_turn_and_a_line_of_screws_is_held_over_washers():
    """Review fixes 7 and 8: a plate's own rotational stiffness at an attach point (its other nodes held) is finite
    and positive about every row; a joint's three screws on one line are held over washers, said so."""
    part = box_plate(200.0, 160.0, 6.0, [], False)
    line = tuple(_screw((x, 30.0, -3.0)) for x in (40.0, 50.0, 60.0))
    attach = [(np.array((-60.0, -40.0, -3.0)), kp.PlateAttachment("joint", _group(-60.0, -40.0, -3.0), "a")),
              (np.array((50.0, 30.0, -3.0)), kp.PlateAttachment("joint", line, "b"))]
    pm = kp.plate_member(part, attach, 69000.0, 0.33, "plate")
    assert pm.rigid == (0,) and pm.one_or_two == 1
    assert "1 group of one or two screws (or on one line) held over its washers" in pm.words(), pm.words()
    turn = pm.turn(attach[1][0], np.eye(3))
    assert all(0 < k < np.inf for k in turn), turn
    # a joint between two other parts scales by the loop's softest member: a plate's softest node about each row
    anywhere = pm.turn(None, np.eye(3))
    assert anywhere == tuple(min(a, b) for a, b in zip(turn, pm.turn(attach[0][0], np.eye(3)))), anywhere
