"""R3 Task 4 (spec §1): plates on `tip_ok`'s loop as Ritz superelements (`aicad.kernel.plates`). The router's five
flat plates (the base, the left upright, X's motor plate, X's and Y's moving plates) are superelements, their terms
"derived" with the model's words (degree, outline, patches, the boss's cap); its four foot brackets (angles) fail the
gate and keep R2's band, saying why. A rebuild reads the condensed plate from the solve store (no condensation); a
stage whose moving plate has holes reads softer than the same stage's plate without; a refusal falls back, a broken
invariant does not."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel import tip
from aicad.structure import plates as sp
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
    real_shape, real_solve = tip._shape, tip.solve_loop

    def shape(node, decl, profile):
        got["loop"] = real_shape(node, decl, profile)
        return got["loop"]

    def solve(node, loop, decl):
        got["readings"], got["forces"] = real_solve(node, loop, decl), [f for _, _, f in decl.loads]
        return got["readings"]

    tip._shape, tip.solve_loop = shape, solve
    try:
        [c] = [c for c in build_file("parts/router.py", root=root, only=["tip_ok wood"]).checks
               if c.name == "tip_ok wood"]
    finally:
        tip._shape, tip.solve_loop = real_shape, real_solve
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
    assert "(1 held rigidly at its screws at the stiff end, the rest mean)" in loop.terms["base"].model
    # a straddle may turn on them: their two couplings differ
    assert all(loop.terms[k].uncertain for k in PLATES)
    # the record says it, a plate's ranked line too
    words = {i.name: i.value for i in check.inputs}
    assert any(name.endswith(": base") and "(derived): base: aluminium_6061, a plate superelement" in value
               for name, value in words.items()), words
    assert "left: aluminium_6061, a plate (Ritz, its patches rigid at their screws to mean) (derived)" in \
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

    from aicad.kernel import plates as kp
    from aicad.structure.data import material

    _, loop, _, _ = router
    pm = loop.terms["left"].plate
    b, sources = pm.built, [(p, kp.Source("point")) for p, _ in pm.points]
    data, axis = material("aluminium_6061"), np.array((0.0, 0.0, 1.0))

    def refuse(*a, **k):
        raise kp.PlateError("patch 1 lies outside the plate: why")

    monkeypatch.setattr(kp, "plate_member", refuse)
    assert tip._plate(b, data, (0.0, 1.0), axis, 69000.0, sources, "left") == \
        (None, "patch 1 lies outside the plate: why")

    def broken(*a, **k):
        raise sp.PlateInvariant("seven free motions")

    monkeypatch.setattr(kp, "plate_member", broken)
    with pytest.raises(sp.PlateInvariant):
        tip._plate(b, data, (0.0, 1.0), axis, 69000.0, sources, "left")
