"""R2 fix D2 (fix-D-rereview m4, m5, m6): a refusal inside the report's extra solves (the deciding set's mixed
configurations, the first mode's cutter at its own stiffness) never aborts a check whose verdict is decided; a vector
load's words read "along it", never "along along it"; the belt check refuses a loop a belt drives, never a
screw-driven loop with a belt clamped to its frame."""
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest

from aicad import build_file
from aicad.structure.kernel import stiffness_measured as tip, stiffness_report as tip_report
from aicad.structure.kernel import stiffness_loops
from aicad.kits.cnc.kernel import tip_tool  # E6: the tool's holder is the tool end's
from aicad.kits.mech.belt import Belt
from aicad.structure.frame import IllConditioned
from tests.mech.test_r2_tip_shared import IGNORE, ROUTER, SHARED


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    out = Path(shutil.copytree(ROUTER, tmp_path_factory.mktemp("m") / "router", ignore=IGNORE))
    (out / "parts" / "shared.py").write_text(SHARED.format(within=0.1))
    return out


def _undecided():
    """A refusal in the report's extra solves: R2's `Undecided`, retired in R3 (spec §6); now R3's "too soft to
    read", the refusal the solver can still make there."""
    return IllConditioned(["bed"], reason="too-soft", condition=2e13)


def test_a_refusal_in_the_reports_extra_solves_never_aborts_a_decided_check(root, monkeypatch):
    """The Z stage's tip_a straddles along y and z, decided by the cutter and the nose: with every mixed configuration (some terms
    stiff, the rest soft) and the cutter's own-stiffness solve refused, the check still straddles, its bands as before,
    and its deciding line and first mode say they can't tell."""
    def tip_a():
        [c] = [c for c in build_file("parts/shared.py", root=root, only=["tip_a"]).checks if c.name == "tip_a"]
        return c

    before = tip_a()
    # fab gaps 2026-11-08: the spindle's nose read from its shaft, the cutter and the nose settle it together (was
    # "decides: cutter (", alone)
    assert before.warns == "stiffness-straddles" and "  decides: cutter and spindle's nose together (" in \
        before.message, before.message
    real = tip_report.solve_pose

    def refusing(node, loop, decl, k, end_of=lambda term: "centre", outer=None, spring_end=None, own=False):
        ends = {end_of(key) for key in loop.terms}
        if own or ends == {"stiff", "soft"}:
            raise _undecided()
        return real(node, loop, decl, k, end_of, outer, spring_end, own)

    monkeypatch.setattr(tip_report, "solve_pose", refusing)
    # R3 Task 7: the first mode's own-stiffness solve is `tip.mode_solve` (the cutter at its own stiffness, every
    # term at its centre: the configuration R2's `solve_pose(..., own=True)` was), refused the same way
    monkeypatch.setattr(tip, "mode_solve", lambda *args, **kw: (_ for _ in ()).throw(_undecided()))
    after = tip_a()
    assert after.status == before.status and after.warns == "stiffness-straddles", after.message
    heads = [[line for line in c.message.splitlines() if " N/µm (" in line] for c in (before, after)]
    assert heads[0] == heads[1], heads
    assert "  decides: can't tell which terms settle it (too soft to read (ill-conditioned)" \
        in after.message, after.message  # R3: the too-soft refusal (was R2's Undecided)
    assert "test the loop itself, a dial at the tip" in after.message
    # R3 Task 7: the band's line is "first mode <f>Hz (lumped; ...)", none printed where the solve is refused
    assert "  first mode along y: can't tell (" in after.message and "Hz (lumped; Dunkerley " not in after.message


def test_a_vector_loads_words_read_along_it_once():
    assert tip.along_words("along it") == "along it" and tip.along_words("x") == "along x"


class _Belt(Belt):
    """A belt by its clamped ends alone (`_belted` reads nothing else)."""

    def __init__(self, ends):
        object.__setattr__(self, "_clamped", ends)

    @property
    def ends(self):
        return self._clamped


def test_a_belt_drives_the_loop_only_where_it_pulls_a_part_that_slides(monkeypatch):
    """m6: a screw-driven loop (its slide named) with an open belt clamped to its bed, which no slide of the check
    carries, is read; clamped to the plate the slide carries, refused; with no slide named, a belt on a part of the
    loop that can slide (a carriage, the plate it holds) is refused, on the bed not."""
    from aicad.kernel import loads
    from aicad.kits.mech.kernel import covers_measured as covers

    bed, plate, slide = object(), object(), object()
    owners = {"bed": bed, "plate": plate}

    def node(clamped):
        belt = SimpleNamespace(part=_Belt([SimpleNamespace(owner=owners[clamped])]))
        return SimpleNamespace(children={"belt": belt, "bed": SimpleNamespace(part=bed),
                                         "plate": SimpleNamespace(part=plate)}, part=object())

    monkeypatch.setattr(loads, "units_of", lambda n, part: [k for k, v in owners.items() if v is part])
    monkeypatch.setattr(covers, "_carried", lambda part, s, top: part is plate and s is slide)
    loop = {"bed", "plate"}
    assert stiffness_loops._belted(node("bed"), loop, [slide]) is None  # the m6 false refusal: a belt on the frame
    assert stiffness_loops._belted(node("plate"), loop, [slide]) == ("belt", "plate")
    assert stiffness_loops._belted(node("plate"), loop, (), moving={"plate"}) == ("belt", "plate")
    assert stiffness_loops._belted(node("bed"), loop, (), moving={"plate"}) is None


def test_a_bounded_joint_whose_own_member_has_no_beams_takes_the_loops_softest_member():
    """fix-C3-report concern 1 (T4 I3: never pinned inside the band): a one-screw joint between a member with no beams
    and a block reads EC3's soft end over the loop's softest member that can scale it, never pinned at its soft end;
    where the joined member scales it, its own reading stands."""
    from aicad.structure.frame import Beam

    nodes = [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 200.0, 0.0)]

    def member(*beams):
        return SimpleNamespace(beams=[SimpleNamespace(beam=b) for b in beams])

    bar = Beam(0, 1, 70000.0, 26000.0, 100.0, 833.0, 833.0, 1400.0, 80.0, 80.0, (0.0, 1.0, 0.0))
    long_ = Beam(2, 3, 70000.0, 26000.0, 100.0, 833.0, 833.0, 1400.0, 80.0, 80.0, (1.0, 0.0, 0.0))
    members = {"empty": member(), "bar": member(bar), "long": member(long_)}
    joint = SimpleNamespace(a="empty", b="block", pattern="single", frame=((1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                                                                          (0.0, 0.0, 1.0)),
                            screws=[SimpleNamespace(screw=SimpleNamespace(name="M5"))], held=lambda bound: (0, 1, 2))
    band = stiffness_loops._bounded(joint, members, SimpleNamespace(nodes=nodes))
    assert all(0 < k < float("inf") for k in band.soft[3:]), band.soft
    assert "the loop's softest member" in band.model and "pinned at its soft end" not in band.model, band.model
    joint.a = "bar"  # its own member scales every row: read over it
    own = stiffness_loops._bounded(joint, members, SimpleNamespace(nodes=nodes))
    assert all(0 < k < float("inf") for k in own.soft[3:]) and "the loop's softest" not in own.model, own.model


def test_the_tools_holder_is_chosen_the_same_every_run():
    """Final review m11 (R2 fix H2): the holder was `next(...)` over a set, so a cutter linking two parts was held by
    whichever string hashing put first. A block (the spindle) before a member, then by name, whatever the order."""
    role = {"cutter": "tool", "spindle": "block", "arm": "member", "cap": "block", "off": "block"}
    loop = {"cutter", "spindle", "arm", "cap"}
    for order in (["arm", "spindle", "cap", "off"], ["off", "cap", "arm", "spindle"], ["spindle", "off", "arm", "cap"]):
        adj = {"cutter": dict.fromkeys(order)}  # an ordered stand-in for the set
        assert tip_tool._holder("cutter", adj, loop, role) == "cap"
    assert tip_tool._holder("cutter", {"cutter": {"arm", "off"}}, loop, role) == "arm"
    assert tip_tool._holder("cutter", {"cutter": {"off"}}, loop, role) is None
