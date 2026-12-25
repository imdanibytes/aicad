"""R3 Task 4 on the router (the stage and the kernel's half are in `tests/mech/test_tip_plates.py`): the router's five
flat plates (the base, the left upright, X's motor plate, X's and Y's moving plates) are superelements, their terms
"derived" with the model's words; its four foot brackets (angles) fail the gate and keep R2's band, saying why; a
refusal falls back, a broken invariant does not; the box and the slices read the router's members alike."""
import shutil
from pathlib import Path

import numpy as np
import pytest

from aicad import build_file
from aicad.kits.structure.kernel import plate_measured as kp
from aicad.kits.structure.kernel import stiffness_measured as tip
from aicad.kits.structure.kernel import stiffness_loops
from aicad.kits.structure.kernel import stiffness_loops as tip_loops  # where the loop's shapes are read
from aicad.kits.structure import plates as sp
from tests.mech.test_tip_loop import IGNORE, ROUTER
from tests.mech.test_tip_plates import PLATES, BRACKETS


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


def test_a_refusal_falls_back_and_a_broken_invariant_does_not(router, monkeypatch):
    """`_plate`: a `PlateError` is R2's band with its words; a `PlateInvariant` is a bug and propagates."""

    from aicad.kits.structure.kernel import plate_measured as kp
    from aicad.strength.data import material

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
