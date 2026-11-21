"""R2 Task 7 (spec §4 "What it reports", "The verdict", §11.2 "Honesty, tested"): `tip_ok`'s report on the router:
the band with its centre against the stated target, the terms ranked by share (the cutter first), every term in the
record with its kind and its band, the omitted terms with their break-evens (never a number for the spindle's nose),
play apart, the deciding terms with their fixes and tests, the kinds counted with the outer bounds, the accuracy line
printed beside the band, the first mode; the aluminium point's play over its allowance; a torque stated closes the
face-to-face joints; a spindle's stated nose stiffness is a term, not an omission. R2 fix D (T7 I4, I5): a torque
too low for the router's joints fires `decompresses` (their interaction, M_u/M_dec,u + M_v/M_dec,v) and `slips` from
tip_ok, each secondary warning naming its code and the allow that covers it."""
import re
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ROUTER = Path(__file__).parents[2] / "examples" / "router"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

TIPS = '''
from aicad import *
from aicad.kits import cnc, mech
from aicad.kits.cnc import C3D_201, EndMill, EndMillSpec, Spindle
from parts.router import COLLET, NOSE, Router, ZStage


class TipRouter(Router):
    end_mill: EndMillSpec = C3D_201  # the #201, 45.5mm out, whatever the example's own

    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z],
                          name="wood")
        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=15 * N, within=0.025 * mm, by=[x, y, z],
                          name="aluminium")
        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, k=0.3 * N / um, by=[x, y, z],
                          torque=0.5 * N * m, name="torqued")
        yield cnc.tip_ok(self.x.cutter.tip, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z],
                          torque=0.05 * N * m, name="loose")


class StiffZ(ZStage):
    """Z alone, its spindle's nose stated."""

    end_mill: EndMillSpec = C3D_201

    def tool_extras(self, lay):
        self.spindle = Spindle("DC52_500W", nose=NOSE, stiffness=2 * N / um)
        joint(self.plate.saddle, self.spindle.clamp)
        self.cutter = EndMill(spec=self.end_mill, collet=COLLET)
        joint(self.spindle.nut, self.cutter.nut)
        from lib.router_parts import BORE_Z, CAP_X, ClampCap, cradle_x

        cx = self.pos + cradle_x(self.end_mill)
        self.cap_a = ClampCap().at(cx - CAP_X, 0 * mm, BORE_Z)
        self.cap_b = ClampCap().at(cx + CAP_X, 0 * mm, BORE_Z)

    def checks(self):
        yield cnc.tip_ok(self.cutter.tip, self.bed, load=30 * N, within=0.1 * mm, by=[self.slide])


__main_part__ = TipRouter
'''


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("r") / "router", ignore=IGNORE))
    (root / "parts" / "tips.py").write_text(TIPS)
    return root


LOOPS: dict = {}  # each check's (node, loop, decl), as the report read them (R2 fix D: the deciding set re-solved)


@pytest.fixture(scope="module")
def tips(project):
    from aicad.structure.kernel import stiffness_report as tip_report

    real = tip_report.report

    def report(node, decl, loop, readings, profile, **kw):  # R3 Task 8: `calibrated=` passed through
        LOOPS[decl.name] = (node, loop, decl)
        return real(node, decl, loop, readings, profile, **kw)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tip_report, "report", report)
        result = build_file("parts/tips.py", root=project, only=["wood", "aluminium", "torqued", "loose"])
    return {c.name: c for c in result.checks}


def _block(message: str, label: str) -> str:
    """One direction's lines of a report."""
    start = message.index(f"along {label} at ")
    end = message.find("\nstraddles: ", start + 1)
    nxt = [i for i in (message.find("\nstraddles: ", start + 1), message.find("\npasses even", start + 1),
                       message.find("\nfails even", start + 1)) if i > 0]
    return message[start:min(nxt) if nxt else len(message)]


def test_the_band_its_centre_and_its_target_with_its_inputs(tips):
    c = tips["wood"]
    assert c.passed and c.warns == "stiffness-straddles", c.message
    x = _block(c.message, "x")
    assert "N/µm (" in x and "at 30N, centre " in x and "against 0.3 N/µm (0.1mm at 30N, stated)" in x, x


def test_the_terms_ranked_the_nose_then_the_cutter_each_with_its_kind_and_band(tips):
    """Fab gaps 2026-11-08: the spindle's nose read from its shaft is first, the cutter second (was
    `test_the_terms_ranked_the_cutter_first_each_with_its_kind_and_band`, the nose omitted)."""
    c = tips["wood"]
    x = _block(c.message, "x")
    assert "  1. its nose from its shaft: Ø8, its last 40mm a Ø16 chuck on 2 x 608" in x and "(typical)  30.4µm–301µm" \
        in x, x
    # R2 fix B (T3 I2): the #201's 3 flutes take the soft end at 0.6·D (assumed), Ø3.81 and 152µm, not 0.7·D's 81.9
    assert "  2. x.z.cutter: carbide rod 45.5mm out of its nut, stepped to whole at Ø3.81" in x, x
    assert "21.8µm–152µm" in x
    terms = [i for i in c.inputs if i.name.startswith("along x: ")]
    assert len(terms) >= 10
    for i in terms:  # every term in the record: its band and its kind (no stiffness without its band)
        assert "µm–" in i.value and any(f"({k}): " in i.value for k in ("sourced", "given", "derived", "typical",
                                                                          "unverified", "placeholder", "bounded")), \
            i.value


def test_an_omitted_collet_gives_a_break_even_never_a_number(tips):
    """Fab gaps 2026-11-08: the nose is read from the DC52's shaft and bearings, the collet omitted apart, with its
    break-even (a spindle with no shaft omits its nose so: tests/mech/test_r3_measured.py's NutZ). Was
    `test_an_omitted_nose_gives_a_break_even_never_a_number`."""
    x = _block(tips["wood"].message, "x")
    assert "x.z.spindle's collet (the stiff end holds only if it is over " in x and "Spindle(..., stiffness=)" in x
    assert "x.z.spindle's nose (the stiff end holds" not in x
    assert "x.screw's motor's holding stiffness (the stiff end holds only if it is over " in x
    z = tips["wood"].message[tips["wood"].message.index("along z at "):]
    assert "x.z.spindle's collet (radial: it does not move the tip along the tool)" in z, z


def test_play_is_apart_and_the_deciding_terms_name_a_fix_and_a_test(tips):
    x = _block(tips["wood"].message, "x")
    assert "play, apart: x.screw's nut ≤ 50µm (THK General Catalog A15-19, Table 13)" in x, x
    # R2 fix D (T7 I6): the set that settles it (was "decides: x.z.cutter (", its swing alone); fab gaps 2026-11-08:
    # with the nose read no three settle it, and each of the three named carries its fix and test
    assert "  decides: no set of up to three settles it (" in x and "test: a dial at the tip" in x, x
    assert "x.z.spindle's nose: a stiffer spindle; test: a dial at the nut under a known side load" in x, x


def test_the_kinds_the_outer_bounds_the_accuracy_line_and_the_first_mode(tips):
    x = _block(tips["wood"].message, "x")
    assert "  terms: " in x and " bounded, " in x and "outer bounds " in x and "(rigid)" in x
    assert "uncalibrated: lumped models like this have been 11% to 2x off measured (Røsjordet & Hovland)" in x
    # R3 Task 7: the first mode as a band (was "first mode along x ≤ …Hz (Rayleigh, an upper bound)")
    assert re.search(r"\n  first mode [\d.]+Hz \(lumped; Dunkerley [\d.]+ ≤ f ≤ Rayleigh [\d.]+\)(?:\n|$)", x), x


def test_at_the_aluminium_point_play_alone_is_over_its_allowance(tips):
    """60–70µm of play against 25 (the feasibility study §4): said beside the verdict, which leads. (R3 Task 4: its
    plates superelements, X with the #201 fails even at its stiff end, 29.6µm (29.3 before Z's sheet bracket;
    0.14–0.51 N/µm against 0.6), the plates' stiff ends no longer R2's rigid bounds; Y and Z straddle. Was: a pass with the straddle's warning,
    X 21.9µm at its stiff end.) Fab gaps 2026-11-08: the spindle's nose read from its shaft, its top term, X and Y fail
    even at their stiff ends (X was 29.6µm); Z straddles."""
    c = tips["aluminium"]
    head = re.match(r"tip_ok along x even the stiff end moves ([\d.]+)µm, over 25µm: the top term is x\.z\.spindle's "
                    r"nose", c.message)
    assert not c.passed and head and float(head[1]) > 40, c.message
    assert "fails even at the stiff end: along y at " in c.message, c.message
    # review fix 1: the stiff end takes its plates rigid at their screw centres, not a proven bound: the fail says so
    head = c.message.split("\n")[0]
    assert head.endswith("; its stiff end takes its plates rigid at their screw centres (a clamped washer may be "
                         "stiffer)"), head
    assert "\nstraddles: along z at " in c.message, c.message
    assert "along x play alone, " in c.message and "is over the 25µm allowed" in c.message, c.message


def test_a_stated_torque_closes_the_face_to_face_joints(tips):
    wood, torqued = tips["wood"].message, tips["torqued"].message
    assert "stays closed: " in wood and "stays closed: " not in torqued
    assert "against 0.3 N/µm (0.3 N/µm, stated)" in torqued, torqued


def test_a_stated_nose_stiffness_is_a_term(project):
    result = build_file("parts/tips.py:StiffZ", root=project, only=["tip_ok"])
    [c] = [c for c in result.checks if c.name.startswith("tip_ok")]
    assert "spindle's nose" not in c.message.split("omitted:")[-1].split("\n")[0], c.message
    assert any("spindle's nose" in i.name and "(given)" in i.value for i in c.inputs), \
        [i.name for i in c.inputs]


def test_a_torque_too_low_decompresses_and_slips_from_tip_ok(tips):
    """At 0.05N·m a screw's preload is a tenth of 0.5N·m's: the joints' moments at the worst pose open a corner (their
    interaction over 1, with both moments and both decompression moments said) and their shear passes μ·n·F_p."""
    c = tips["loose"]
    assert c.passed and c.warns == "stiffness-straddles", c.message
    got = re.findall(r"\(([xyz]), at the worst pose for the tip\): M_u/M_dec,u \+ M_v/M_dec,v = ([\d.]+), over 1 "
                     r"\(([\d.e+-]+) and ([\d.e+-]+)N·m against ([\d.e+-]+) and ([\d.e+-]+)N·m\)", c.message)
    assert got, c.message
    for _, opening, m_u, m_v, dec_u, dec_v in got:
        assert float(opening) > 1
        assert float(opening) == pytest.approx(float(m_u) / float(dec_u) + float(m_v) / float(dec_v), rel=0.02)
    assert re.search(r"N across it over μ·n·F_p [\d.]+N \(μ 0.2, a placeholder\)", c.message), c.message
    assert "M_u/M_dec,u" not in tips["torqued"].message  # at 0.5N·m they stay closed


def test_each_secondary_warning_names_its_code_and_the_allow_that_covers_it(tips):
    """T7 I5: the check warns with the straddle's code; every other warning's line says its own code and that the
    straddle's allow covers it, so an allow written for the cutter never covers a joint's opening unsaid."""
    loose, aluminium = tips["loose"].message, tips["aluminium"].message
    for line in loose.splitlines():
        if "M_u/M_dec,u" in line and "over 1" in line:
            assert line.endswith("(also decompresses: allow('stiffness-straddles', ...) covers it with this check)"), \
                line
        if "over μ·n·F_p" in line:
            assert line.endswith("(also slips: allow('stiffness-straddles', ...) covers it with this check)"), line
    # R3 Task 4: the aluminium check fails (X at its stiff end), which no allow covers: each play line names its own
    # code. Was: "(also play-exceeds: allow('stiffness-straddles', ...) covers it with this check)" on a straddle.
    play = [line for line in aluminium.splitlines() if "play alone" in line]
    assert not tips["aluminium"].passed
    assert len(play) == 3 and all(line.endswith("or allow more (play-exceeds)") for line in play), play


def test_the_deciding_set_settles_the_straddle_and_no_smaller_part_of_it_does(tips):
    """T7 I6 (the controller's decision): the terms named are a fix that settles it. Re-solved here: with them at
    their stiff ends and every other term at its soft end the tip stays within the allowance at every pose; with any
    one of them left soft it does not (on the #201 before the fix, the cutter alone, the top swing named, left X at
    101µm, a straddle still)."""
    from itertools import combinations

    from aicad.structure.kernel import stiffness_measured as tip
    from aicad.structure.kernel.stiffness_report import _along

    checked = []
    for name in ("wood", "aluminium"):
        c, (node, loop, decl) = tips[name], LOOPS[name]
        for d, (label, _, f) in enumerate(decl.loads):
            block = _block(c.message, label)
            line = next((ln for ln in block.splitlines() if ln.startswith("  decides: ")), None)
            if line is None or line.startswith("  decides: no set"):
                continue
            named = line[len("  decides: "):].split(" (")[0].removesuffix(" together")
            group = named.replace(", ", " and ").split(" and ")
            assert all(t in loop.terms for t in group), (named, list(loop.terms))
            allowed = f / decl.target

            def worst(g):
                return max(_along(node, decl, loop, tip.solve_pose(node, loop, decl, k, lambda key: "stiff" if key in g
                                                                   else "soft"), d, k)
                           for k in range(len(loop.poses)))

            assert worst(group) <= allowed * (1 + 1e-9), (name, label, group)
            for smaller in combinations(group, len(group) - 1):
                assert worst(smaller) > allowed, (name, label, smaller)
            checked.append(group)
    # fab gaps 2026-11-08: with the nose read, wood X and aluminium Z straddle with no set of three settling them and
    # aluminium X and Y fail, so fewer straddles name a set (was `len(checked) >= 3`)
    assert checked and any(len(g) >= 2 for g in checked), checked


def test_a_straddle_no_set_settles_names_the_test_of_the_loop_itself(tips):
    """At the aluminium point Z's soft end stays over 25µm with any three terms at their stiff ends (the base, its
    feet's joints and a bracket: still 25.7µm): the report says so and names the test that would settle it, a dial at
    the tip. (R3 Task 4: was X's, which now fails at its stiff end.)"""
    z = _block(tips["aluminium"].message, "z")
    assert "  decides: no set of up to three settles it (" in z and "test the loop itself, a dial at the tip under a known load" in z, z
    assert "the soft end is still 25.7µm, over the 25µm allowed" in z, z


def test_the_four_checks_share_one_geometry_each_joint_at_its_own_torque(tips):
    """R2 fix D2 (m7): wood, aluminium, torqued and loose read one loop's geometry (its frame, its reduction, its
    reductions by band end), each with its own bands: a face-to-face joint closed to zero preload where no torque is
    stated, at 0.5 or 0.05N·m where the check states it; the drive at each check's force."""
    loops = {name: LOOPS[name][1] for name in ("wood", "aluminium", "torqued", "loose")}
    first = loops["wood"]
    assert all(lp.frame is first.frame and lp.linear is first.linear and lp.reduced is first.reduced
               for lp in loops.values())
    joints = [k for k in first.terms if k.startswith("the joint ")]
    assert joints, list(first.terms)
    for name, words in (("wood", "closed to zero preload"), ("torqued", "at 0.5N·m"), ("loose", "at 0.05N·m")):
        assert all(words in loops[name].terms[k].short for k in joints), (name, [loops[name].terms[k].short
                                                                                 for k in joints])
    drive = [k for k in first.terms if k.endswith("'s drive")]
    springs = {name: {s.term: s for s in lp.springs[0]} for name, lp in loops.items()}
    assert drive and all(springs["wood"][k].band.at("soft") != springs["aluminium"][k].band.at("soft") for k in drive)


def test_a_sliced_member_with_no_band_says_it_reads_as_a_beam(tips):
    """fix-D-rereview m1: the spindle's mount is sliced, its boss and cradle over half its length, and its median
    slice is under `PLATE_RATIO` times as wide as deep, so no plate band: its term says so, never a bare "derived"
    as if certain."""
    terms = LOOPS["wood"][1].terms
    model = terms["x.z.plate"].model
    assert terms["x.z.plate"].band is None and terms["x.z.plate"].kind == "derived"
    assert re.search(r"x\.z\.plate: aluminium_6061, sliced; read as a beam, no plate band: its median slice "
                     r"[\d.]+ x [\d.]+mm under 5x as wide as deep", model), model
    assert all("read as a beam" not in t.model for t in terms.values() if t.band is not None)
