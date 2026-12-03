"""Geometric lints (spec §4.2): thin-wall, potential-overhang,
exceeds-build-volume and unused-port, reported as `Diagnostic`s (§4.3)."""
import ast
import json
from pathlib import Path

import pytest

from aicad.core.features import Box, Fillet, Shell
from aicad.core.part import Part
from aicad.core.part_joints import mate
from aicad.core.units import Bound, Length, deg, mm
from aicad.diagnostics import Diagnostic
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, centroid
from aicad.kernel.lint import lint
from aicad.profile import Profile


def fdm(**fields) -> Profile:
    """A profile declaring FDM printing, the process whose lints these tests exercise."""
    return Profile(process="fdm", sections={"fdm": fields})


def of(diags, code):
    return [d for d in diags if d.code == code]


# --- Diagnostic --------------------------------------------------------------


def test_to_dict_carries_every_field_with_units_rendered():
    d = Diagnostic(
        "warning", "thin-wall", "plate", "wall is 0.5mm thick",
        source="parts/plate.py:3", measured=0.5 * mm, expected=Bound(">=", 0.8 * mm), location=(1.0, 2.0, 3.0),
    )
    assert d.to_dict() == {
        "level": "warning",
        "code": "thin-wall",
        "path": "plate",
        "source": "parts/plate.py:3",
        "message": "wall is 0.5mm thick",
        "measured": {"value": 0.5, "unit": "mm"},
        "expected": {"op": ">=", "value": {"value": 0.8, "unit": "mm"}},
        "location": [1.0, 2.0, 3.0],
        "suppressed_reason": None,
        "subject": [],
    }
    json.dumps(d.to_dict())  # JSON-ready


def test_to_dict_defaults_are_none():
    d = Diagnostic("info", "unused-port", "a.b", "port 'x' is not used by any mate")
    out = d.to_dict()
    assert out["source"] is None and out["measured"] is None and out["expected"] is None
    assert out["location"] is None and out["suppressed_reason"] is None


def test_diagnostic_rejects_unknown_level():
    with pytest.raises(AicadError):
        Diagnostic("fatal", "thin-wall", "plate", "nope")


def test_diagnostics_module_is_pure_python():
    src = Path(__file__).parents[2] / "src" / "aicad" / "diagnostics.py"
    imported = set()
    for node in ast.walk(ast.parse(src.read_text())):
        if isinstance(node, ast.Import):
            imported |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            imported.add(node.module or "")
    assert not any(m == "OCP" or m.startswith(("OCP.", "aicad.kernel")) for m in imported), imported


# --- thin-wall -----------------------------------------------------------------


class Plate(Part):
    t: Length = 0.5 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, self.t)


class Tub(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)
        self.hollow = Shell(self.body.top, 0.6 * mm)


def _stmt_line(start: str) -> str:
    """`file.py:LINE` of the one statement in this file starting with `start`."""
    lines = Path(__file__).read_text().splitlines()
    (n,) = [i for i, line in enumerate(lines, 1) if line.strip().startswith(start)]
    return f"{__file__}:{n}"


def test_thin_wall_fires_on_half_millimetre_plate():
    part = Plate(t=0.5 * mm)
    diags = of(lint(evaluate(part), fdm()), "thin-wall")
    assert len(diags) == 1
    (d,) = diags
    assert d.level == "warning"
    assert d.path == "plate" and d.source == _stmt_line("self.body = Box(20 * mm, 20 * mm, self.t)")
    assert d.measured.value == pytest.approx(0.5) and d.measured.dim == "length"
    assert str(d.expected) == ">= 0.8mm"
    assert d.location == pytest.approx((0.0, 0.0, 0.25))
    assert "0.5mm" in d.message


def test_thin_wall_quiet_on_two_millimetre_plate():
    assert of(lint(evaluate(Plate(t=2 * mm)), fdm()), "thin-wall") == []


def test_thin_wall_follows_profile_min_wall():
    assert of(lint(evaluate(Plate(t=2 * mm)), fdm(min_wall=3 * mm)), "thin-wall") != []


def test_thin_wall_fires_on_shell_walls_once_per_pair():
    diags = of(lint(evaluate(Tub()), fdm()), "thin-wall")
    # four side walls and the floor; each opposite-face pair reported once
    assert len(diags) == 5
    assert all(d.measured.value == pytest.approx(0.6) for d in diags)
    floor = [d for d in diags if d.location[2] == pytest.approx(0.3)]
    assert len(floor) == 1
    # the shell made the walls thin: its line, the latest feature on either face
    assert {d.source for d in diags} == {_stmt_line("self.hollow = Shell(")}


# --- potential-overhang ----------------------------------------------------------


class TBridge(Part):
    """A 30mm deck on a 10mm post: the deck's underside overhangs both sides."""

    def build(self):
        self.post = Box(10 * mm, 10 * mm, 10 * mm)
        self.deck = Box(30 * mm, 10 * mm, 4 * mm).on(self.post.top)


class RoundedBridge(Part):
    """A deck overhanging a post on all sides, its front-bottom edge rounded:
    the fillet's mid-UV normal points exactly 45deg down, i.e. at the default
    limit. The 2mm radius is well inside what OCCT builds here: the deck is
    10mm thick and its front edge is 10mm clear of the post (radii up to 8mm
    build), so the fixture is not near a fillet failure."""

    def build(self):
        self.post = Box(20 * mm, 20 * mm, 20 * mm)
        self.deck = Box(60 * mm, 40 * mm, 10 * mm).on(self.post.top)
        self.round = Fillet(2 * mm, edges_between=(self.deck.front, self.deck.bottom))


def test_overhang_fires_on_bridge_underside_only():
    diags = of(lint(evaluate(TBridge()), fdm()), "potential-overhang")
    assert diags, "the deck underside overhangs"
    for d in diags:
        assert d.level == "warning" and d.path == "t_bridge"
        assert d.source == _stmt_line("self.deck = Box(30 * mm")  # the feature that overhangs, not the class
        assert d.location[2] == pytest.approx(10.0)  # the deck underside, not the post bottom on the plate
        assert d.measured.value == pytest.approx(90.0) and d.measured.dim == "angle"
        assert str(d.expected) == "<= 45deg"
        assert "heuristic" in d.message and "90deg" in d.message


def test_overhang_ignores_bottom_face_on_build_plate():
    diags = of(lint(evaluate(Plate(t=2 * mm)), fdm()), "potential-overhang")
    assert diags == []


def test_overhang_planar_face_exactly_at_limit_is_quiet():
    # No primitive can be rotated yet, so tilt the print direction instead:
    # along (0, 1, 1) every downward face of the bridge (deck underside, deck
    # and post fronts) sits at exactly 45deg from vertical.
    diags = of(lint(evaluate(TBridge()), fdm(print_direction=(0, 1, 1))), "potential-overhang")
    assert diags == []


def test_overhang_planar_face_just_past_limit_fires():
    # Along (0, 3, 4)/5 the deck underside is 53.13deg from vertical; the
    # fronts are 36.87deg and stay quiet.
    diags = of(lint(evaluate(TBridge()), fdm(print_direction=(0, 3, 4))), "potential-overhang")
    assert diags
    assert all(d.measured.value == pytest.approx(53.130102, abs=1e-4) for d in diags)


def test_overhang_curved_face_is_sampled_and_a_hanging_round_is_flagged():
    # Friction 21: a curved face is sampled across, not read at its mid-UV
    # normal (45deg here). The round's lower edge meets the flat underside at
    # 90deg. It is 2mm across, under `max_round_top` (5mm), but a round
    # underside prints only when its steep part lies within its radius of the
    # plate, and this one hangs off the deck's edge (harden-2 fix rounds 1
    # to 3): it is flagged at
    # 90deg, at its bottom, at any limit.
    part = RoundedBridge()
    built = evaluate(part)
    rounded = [k.face for k in built.faces(part.round.faces)]
    assert rounded
    lo, hi = bounds(rounded[0])[2], bounds(rounded[0])[5]
    for profile in (fdm(), fdm(max_overhang=40 * deg)):
        diags = of(lint(built, profile), "potential-overhang")
        assert [d for d in diags if "round.face" not in d.message], "the flat deck underside still overhangs"
        found = [d for d in diags if "round.face" in d.message]
        assert found and all(d.measured.value == pytest.approx(90.0, abs=1e-3) for d in found)
        assert all("round underside 2mm across off the plate" in d.message for d in found)
        assert all(d.location[2] == pytest.approx(lo, abs=1e-6) and hi > lo for d in found)  # at the round's bottom


# --- exceeds-build-volume --------------------------------------------------------


class Bar(Part):
    length: Length = 300 * mm

    def build(self):
        self.body = Box(self.length, 20 * mm, 20 * mm)


def test_build_volume_fires_for_300mm():
    diags = of(lint(evaluate(Bar(length=300 * mm)), fdm()), "exceeds-build-volume")
    assert len(diags) == 1
    (d,) = diags
    assert d.level == "warning" and d.path == "bar" and d.source == Bar._source  # no one face: the part
    assert d.measured == (300 * mm, 20 * mm, 20 * mm)
    assert str(d.expected) == "<= 220mm x 220mm x 250mm"
    assert d.location == pytest.approx((0.0, 0.0, 10.0))


def test_build_volume_quiet_for_200mm():
    assert of(lint(evaluate(Bar(length=200 * mm)), fdm()), "exceeds-build-volume") == []


# --- unused-port and tree traversal ------------------------------------------------


class Peg(Part):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 10 * mm)
        self.port("tip", self.body.top)
        self.port("side", self.body.left)
        self.port("base", self.body.bottom)


class Board(Part):
    def build(self):
        self.body = Box(40 * mm, 40 * mm, 4 * mm)
        self.peg = Peg()
        self.port("socket", self.body.top)
        self.port("edge", self.body.front)  # root port: never reported
        mate(self.socket, self.peg.base)


def _line_of(text: str) -> str:
    """`file.py:LINE` of the one line in this file containing `text`."""
    lines = Path(__file__).read_text().splitlines()
    (n,) = [i for i, line in enumerate(lines, 1) if text in line]
    return f"{__file__}:{n}"


def test_unused_port_fires_for_unmated_child_port_only():
    diags = of(lint(evaluate(Board()), fdm()), "unused-port")
    by_path = {d.path: d for d in diags}
    assert sorted(by_path) == ["board.peg.side", "board.peg.tip"]  # not board.peg.base, nor root ports
    for name in ("tip", "side"):
        d = by_path[f"board.peg.{name}"]
        assert d.level == "info"
        assert d.source == _line_of(f'self.port("{name}", self.body.')  # the port() call, not the class
        assert name in d.message
    assert by_path["board.peg.tip"].source != by_path["board.peg.side"].source


class Lid(Part):
    def build(self):
        self.body = Box(40 * mm, 20 * mm, 3 * mm)
        self.port("hinge", self.body.back)


class Case(Part):
    def build(self):
        self.body = Box(50 * mm, 30 * mm, 10 * mm)
        self.lid = Lid()
        self.port("rim", self.body.top)
        self.port("lid_hinge", self.lid.hinge)  # forwarded, then mated
        mate(self.rim, self.lid_hinge)


def test_unused_port_follows_forwarding():
    assert of(lint(evaluate(Case()), fdm()), "unused-port") == []


class Tray(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 0.5 * mm)
        self.port("under", self.body.bottom)


class Rack(Part):
    def build(self):
        self.body = Box(30 * mm, 30 * mm, 5 * mm)
        self.tray = Tray()
        self.port("top", self.body.top)
        mate(self.top, self.tray.under)


def test_lint_runs_over_child_bodies_in_world_position():
    diags = of(lint(evaluate(Rack()), fdm()), "thin-wall")
    assert len(diags) == 1
    (d,) = diags
    assert d.path == "rack.tray" and d.source == _stmt_line("self.body = Box(20 * mm, 20 * mm, 0.5 * mm)")
    assert d.location == pytest.approx((0.0, 0.0, 5.25))  # placed on the rack's top


# --- printed as modelled (final review item 6) ------------------------------------------------


class RibbedLid(Part):
    """A plate with a rib on top: clean as modelled (the plate lies on the bed)."""

    def build(self):
        self.plate = Box(40 * mm, 20 * mm, 3 * mm)
        self.rib = Box(40 * mm, 4 * mm, 4 * mm).on(self.plate.top)
        self.port("outer", self.rib.top)


class Base(Part):
    def build(self):
        self.body = Box(40 * mm, 20 * mm, 10 * mm)
        self.port("top", self.body.top)


class FlippedLid(Part):
    """The lid mated upside down, rib down onto the base: in the assembly
    pose the plate's top overhangs, but each part is printed as modelled."""

    def build(self):
        self.base = Base()
        self.lid = RibbedLid()
        mate(self.base.top, self.lid.outer)


def test_a_lid_clean_on_its_own_stays_clean_when_mated_upside_down():
    assert lint(evaluate(RibbedLid()), fdm()) == []
    built = evaluate(FlippedLid())
    # it really is upside down in the assembly
    lid = built.children["lid"]
    assert centroid(lid.faces(lid.part.plate.bottom).one().face)[2] == pytest.approx(17.0)
    assert lint(built, fdm()) == []


class Pole(Part):
    """240mm tall: fits the 250mm build height as modelled."""

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 240 * mm)
        self.port("flank", self.body.left)


class LyingPole(Part):
    def build(self):
        self.base = Base()
        self.pole = Pole()
        mate(self.base.top, self.pole.flank)


def test_build_volume_uses_the_part_as_modelled():
    built = evaluate(LyingPole())
    _, y0, _, _, y1, _ = bounds(built.children["pole"].body.shape)
    assert y1 - y0 == pytest.approx(240.0)  # lying down in the assembly: longer than the 220mm bed
    assert not of(lint(built, fdm()), "exceeds-build-volume")


def test_lint_locations_stay_in_world_coordinates_for_a_flipped_part():
    class ThinLid(RibbedLid):
        def build(self):
            self.plate = Box(40 * mm, 20 * mm, 0.5 * mm)
            self.rib = Box(40 * mm, 4 * mm, 4 * mm).on(self.plate.top, offset=(0 * mm, 8 * mm))  # at the edge
            self.port("outer", self.rib.top)

    class Flipped(FlippedLid):
        def build(self):
            self.base = Base()
            self.lid = ThinLid()
            mate(self.base.top, self.lid.outer)

    (d,) = of(lint(evaluate(Flipped()), fdm()), "thin-wall")
    assert d.path == "flipped.lid"
    # the plate hangs 4mm above the 10mm base, 0.5mm thick: its middle is at z=14.25
    assert d.location[2] == pytest.approx(14.25)


# --- faces with several tags (m1b review: wordy messages) ------------------------------------------------


class TwinDeck(Part):
    """Two decks side by side on a post: their undersides merge into one face
    carrying both tags."""

    def build(self):
        self.post = Box(10 * mm, 20 * mm, 10 * mm)
        self.deck_a = Box(30 * mm, 10 * mm, 4 * mm).on(self.post.top, offset=(0 * mm, -5 * mm))
        self.deck_b = Box(30 * mm, 10 * mm, 4 * mm).on(self.post.top, offset=(0 * mm, 5 * mm))


def test_a_face_with_several_tags_is_named_by_the_most_specific_plus_a_count():
    diags = of(lint(evaluate(TwinDeck()), fdm()), "potential-overhang")
    assert len(diags) == 2  # a wing either side of the post
    for d in diags:
        assert d.message.startswith("twin_deck.deck_a.bottom (+1) overhangs 90deg"), d.message


def test_face_label():
    from aicad.refs.tags import Tag, between, face_label

    assert face_label([]) is None
    assert face_label([Tag("p.a", "top")]) == "p.a.top"
    assert face_label([Tag("p.b", "top"), Tag("p.a", "top")]) == "p.a.top (+1)"
    # one naming its sources beats a plain role, then the longest
    derived = Tag("p.round", "face", between(Tag("p.a", "top"), Tag("p.a", "front")))
    assert face_label([Tag("p.a", "top"), derived, Tag("p.long_name", "top")]) == f"{derived} (+2)"
    assert face_label([Tag("p.a", "top"), Tag("p.long_name", "top")]) == "p.long_name.top (+1)"


# --- lints per process ----------------------------------------------------------------------


FDM_LINTS = {"thin-wall", "potential-overhang", "exceeds-build-volume"}


class Gantry(Part):
    """Thin (a 0.5mm fin), overhanging (a deck past its post) and oversized
    (300mm long): every FDM lint fires on it."""

    def build(self):
        self.post = Box(300 * mm, 10 * mm, 10 * mm)
        self.deck = Box(300 * mm, 30 * mm, 4 * mm).on(self.post.top)
        self.fin = Box(20 * mm, 0.5 * mm, 10 * mm).on(self.deck.top)


class PrintedGantry(Gantry):
    process = "fdm"


class MilledGantry(Gantry):
    process = "cnc"


class MixedRig(Part):
    """The same geometry made three ways, side by side, under a root that
    names no process (the project default applies to it)."""

    def build(self):
        self.base = Box(10 * mm, 10 * mm, 10 * mm)
        self.printed = PrintedGantry()
        self.milled = MilledGantry().at(0 * mm, 50 * mm)  # side by side: no parts-overlap among them
        self.plain = Gantry().at(0 * mm, 100 * mm)


def test_every_fdm_lint_fires_under_fdm():
    codes = {d.code for d in lint(evaluate(Gantry()), fdm())}
    assert FDM_LINTS <= codes


@pytest.mark.parametrize("kind", ["none", "sls", "cnc"])
def test_no_fdm_lint_fires_under_another_process(kind):
    # R2 Task 11: a cnc part gets the CNC lints (the 0.5mm fin is a cnc-thin-wall), never the FDM ones
    assert [d for d in lint(evaluate(Gantry()), Profile(process=kind)) if not d.code.startswith("cnc-")] == []


def _fdm(diags):  # R2 Task 11: the cnc part's own CNC lints aside
    return [d for d in diags if not d.code.startswith("cnc-")]


def test_each_part_is_linted_with_its_own_process():
    diags = _fdm(lint(evaluate(MixedRig()), Profile()))  # project default: none
    assert {d.path for d in diags} == {"mixed_rig.printed"}
    assert {d.code for d in diags} == FDM_LINTS


def test_a_project_default_reaches_the_parts_that_set_none():
    diags = _fdm(lint(evaluate(MixedRig()), fdm()))
    assert {d.path for d in diags} == {"mixed_rig.printed", "mixed_rig.plain"}  # not the cnc one


def test_a_part_inherits_its_ancestors_process():
    class Frame(Part):
        process = "fdm"

        def build(self):
            self.base = Box(10 * mm, 10 * mm, 10 * mm)
            self.gantry = Gantry()

    diags = lint(evaluate(Frame()), Profile())
    assert {d.path for d in diags} == {"frame.gantry"}


def test_unused_port_fires_under_every_process():
    for profile in (Profile(process="none"), Profile(process="cnc"), fdm()):
        diags = of(lint(evaluate(Board()), profile), "unused-port")
        assert sorted(d.path for d in diags) == ["board.peg.side", "board.peg.tip"]


def test_every_process_lint_has_a_body_lint():
    from aicad.kernel.lint import body_lints
    from aicad.process import processes

    assert {code for p in processes().values() for code in p.lints} == set(body_lints())


# --- unused-port counts joints, .on() and assembly datums (M2a) ----------------------------------------


def test_unused_port_counts_joints_on_and_assembly_datums():
    from aicad import Assembly, Datum, joint

    class Shelf(Assembly):
        def build(self):
            self.a = Peg()
            self.b = Peg().on(self.a.tip)  # a.tip used by .on()
            self.level = Datum.offset(self.b.tip, 5 * mm)  # b.tip used by an assembly datum
            self.c = Peg()
            joint(self.a.side, self.c.base)  # a.side and c.base used by a joint

    diags = of(lint(evaluate(Shelf()), fdm()), "unused-port")
    assert sorted(d.path for d in diags) == ["shelf.a.base", "shelf.b.base", "shelf.b.side", "shelf.c.side",
                                             "shelf.c.tip"]
    assert all(d.message.split(";")[0] == f"port '{d.path.rsplit('.', 1)[1]}' is not used by any joint"
               for d in diags)


class LoadedPeg(Part):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 10 * mm)
        self.port("wall", self.body.left, load="up")  # faces the world: the wall holds it up
        self.port("spare", self.body.top)


class Mount(Part):
    def build(self):
        self.body = Box(40 * mm, 40 * mm, 4 * mm)
        self.peg = LoadedPeg()


def test_unused_port_skips_a_loaded_port():
    # a port with load= is an interface to the world by intent (a wall face), not a forgotten joint
    assert [d.path for d in of(lint(evaluate(Mount()), fdm()), "unused-port")] == ["mount.peg.spare"]
