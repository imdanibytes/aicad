"""R2 fix H1 on `tip_ok`: the belt refusal by role (the final review's I1), the cutter's fix read from the cutter
fitted and its cut (I3), and the cutter's peak shown in the verdict and the load line (the after-probe's stuck point
#2)."""
import shutil
from pathlib import Path
from types import SimpleNamespace

from aicad import build_file
from aicad.structure.kernel import stiffness_measured as tip
from aicad.structure.kernel import stiffness_loops
from tests.mech.test_r2_tip_loop import IGNORE


def _link(slides=(), screws=()):
    return SimpleNamespace(slides=list(slides), screws=list(screws))


def test_the_loops_moving_parts_are_found_by_role():
    """I1: with no slide named, `moving` is every part of the loop when the loop, its sliding joints' and guides'
    edges taken out and its drives' kept, falls apart: a belt clamped anywhere on it then drives it; a loop whose
    drives span its slides holds together, so a belt on its frame drives nothing."""
    links = {frozenset(("bed", "rail")): _link(screws=[1]), frozenset(("rail", "car")): _link(),
             frozenset(("car", "plate")): _link(screws=[1]), frozenset(("plate", "bed")): _link()}  # the drive
    adj = {u: set() for u in ("bed", "rail", "car", "plate")}
    for pair in links:
        a, b = sorted(pair)
        adj[a].add(b)
        adj[b].add(a)
    link = lambda a, b: links[frozenset((a, b))]  # noqa: E731
    loop = set(adj)
    assert stiffness_loops._undriven(adj, loop, [("car", "rail")], link) == set()  # the screw drive spans the guide
    undriven = {u: adj[u] - ({"bed"} if u == "plate" else {"plate"} if u == "bed" else set()) for u in adj}
    assert stiffness_loops._undriven(undriven, loop, [("car", "rail")], link) == loop  # no drive: the carriage side slides
    # the plotter's: a rod held in the frame, a linear bearing on it pressed into a printed carriage
    links = {frozenset(("base", "rod")): _link(), frozenset(("rod", "lm8uu")): _link(slides=[1]),
             frozenset(("lm8uu", "carriage")): _link()}
    adj = {"base": {"rod"}, "rod": {"base", "lm8uu"}, "lm8uu": {"rod", "carriage"}, "carriage": {"lm8uu"}}
    assert stiffness_loops._undriven(adj, set(adj), [], lambda a, b: links[frozenset((a, b))]) == set(adj)
    assert stiffness_loops._undriven({}, set(), [], None) == set()


def test_a_belt_driven_slide_with_no_slides_named_is_refused_naming_r3(tmp_path):
    """I1: the plotter axis's carriage, LM8UU pressed into it and clamped to its GT2 belt, checked against the rods'
    left end with no `by=` nor `at=` (the D2 deep-dive's probe): refused naming §10 and a check that works today, as with `by=[self.slide()]`
    (`test_r2_tip_fixes.py::test_a_belt_driven_slide_on_the_loop_is_refused_naming_r3`), never "a mechanism:
    carriage moves freely" (D2 regressed it: the carriage was not among the parts that can slide)."""
    source = Path(__file__).parents[2] / "examples" / "plotter_axis"
    root = Path(shutil.copytree(source, tmp_path / "axis", ignore=IGNORE))
    (root / "parts" / "tipaxis.py").write_text(
        "from aicad import *\nfrom aicad.kits import cnc, mech\nfrom parts.axis import PlotterAxis\n\n\n"
        "class TipAxis(PlotterAxis):\n    def checks(self):\n"
        "        yield cnc.tip_ok(self.servo.shaft, self.left_end, load=10 * N, within=0.5 * mm)\n\n\n"
        "__main_part__ = TipAxis\n")
    [c] = [c for c in build_file("parts/tipaxis.py", root=root, only=["tip_ok"]).checks if c.name.startswith("tip_ok")]
    assert c.status == "fail" and c.code == "bad-load", c.message
    assert "tip_ok: carriage is driven by the belt belt: " in c.message and "R2 spec §10" in c.message, c.message
    assert "holds_ok(...)" in c.message and "moves freely" not in c.message and "declare its drive" not in c.message


def test_the_cutters_fix_offers_only_what_lowers_its_term():
    """I3: the router's line offered "a shorter catalogue cutter (the shortest 1/4in one, ONSRUD_63_620 ...)", which
    it carries, and "a feed of at least twice the runout" and "a lower-runout collet" for its one flute, where the
    peak only grows with feed (27.3N at 0.04mm a tooth, 81.9N at 0.12) and the runout leaves it (27.3N at 0.05,
    0.021 and 0.019mm). Now the fix reads the cutter fitted and its cut."""
    from aicad.kits.cnc.tip_data import cutter_fix

    onsrud = cutter_fix("ONSRUD_63_620", 6.35, 32.8, 1, [], 1, 0.05)  # the router's: the shortest, one flute
    assert "no catalogue cutter of its Ø6.35 stands out less than the ONSRUD_63_620 (32.8mm)" in onsrud, onsrud
    assert "a larger diameter" in onsrud and "one flute: a higher feed only raises its peak" in onsrud
    assert "at least" not in onsrud and "collet of less runout" not in onsrud
    c201 = cutter_fix("C3D_201", 6.35, 45.5, 3, [("ONSRUD_63_620", 32.8)], 1, 0.05)  # 3 flutes, one effective tooth
    assert "a shorter catalogue cutter of its Ø6.35 (ONSRUD_63_620, 32.8mm out of its collet against the C3D_201's " \
           "45.5)" in c201, c201
    assert "a feed a tooth of at least 0.1mm (twice its 0.05mm runout: every flute cutting, a lower peak) or a " \
           "collet of less runout" in c201, c201
    every = cutter_fix("C3D_201", 6.35, 45.5, 3, [], 3, 0.01)  # every flute cutting already
    assert "every flute cuts already: a higher feed only raises its peak" in every and "collet of less" not in every
    assert cutter_fix("C3D_201", 6.35, 45.5, 3, [], None, None).endswith("or a larger diameter")  # no cut given


def test_a_tool_check_records_its_cuts_teeth_and_runout():
    """I3: `tip_ok` keeps the cut's effective teeth and runout for the fix (none without a cut)."""
    from aicad import N, mm
    from aicad.kits.cnc.tip import TipOk
    from aicad.kits.cnc.cutting import cutting_force
    from aicad.kits.cnc.tool_data import ONSRUD_63_620

    cut = cutting_force("hardwood", ONSRUD_63_620, fz=0.04 * mm, ap=2.5 * mm, ae=6.35 * mm, runout=0.05 * mm)
    assert cut.teeth == 1 and cut.runout == 0.05
    fields = {f.name for f in __import__("dataclasses").fields(TipOk)}
    assert {"teeth", "runout"} <= fields
    assert TipOk(loads=(("x", (1.0, 0, 0), 30.0),)).teeth is None and N is not None
