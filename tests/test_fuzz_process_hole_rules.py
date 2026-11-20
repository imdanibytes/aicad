"""Hole and thread rules fuzz (open core O3 T2, spec §4.3): a process's `HoleRules` and `ThreadRules` alone decide
how a spec hole and a thread are made, on random rules of a kit's process.

- A hole: its sizes are FDM's where the rules add an allowance and the nominal (cnc's) ones otherwise; a plain round
  bore is a teardrop exactly where the rules cut teardrops; a nut trap's roof is bridged exactly where they roof.
- A thread: `[fits] thread` a side exactly where the rules print it, with no tolerance class then; a tapped hole is
  modelled exactly where the rules model it (and `modelled=False` refused there).

    uv run pytest tests/test_fuzz_process_hole_rules.py --hypothesis-profile=fuzz
"""
import pytest
from hypothesis import given, strategies as st

from aicad import hole, mm
from aicad import kit as registry
from aicad.catalog import M3, M8, M10
from aicad.hole.spec import HoleError
from aicad.kit import Kit
from aicad.process import HoleRules, Process, ThreadRules
from aicad.profile import Profile, using
from aicad.thread import metric

FDM = Profile(process="fdm")
SPECS = (hole.clearance(M3), hole.clearance(M8, seat="counterbore"), hole.bore(6 * mm, fit="slide"),
         hole.nut_trap(M3, roof="bridge"), hole.pilot(M3, kind="forming"))


def _sizes(resolved):
    return [(s.shape, round(s.d, 6), s.length, s.flat) for s in resolved.segments]


rules = st.builds(HoleRules, st.booleans(), st.booleans(), st.booleans())
threads = st.builds(ThreadRules, st.booleans(), st.booleans())


@given(holes=rules, threads=threads, spec=st.sampled_from(SPECS))
def test_a_processs_rules_alone_decide_its_holes(holes, threads, spec):
    kit = Kit(name="fz_rules", module="tests.fuzz.fz_rules",
              processes=(Process("fzrule", "a fuzz process", None, ("hole-edge",), holes=holes, threads=threads),))
    with registry.registered(kit), using(FDM):
        got = spec.resolve("fzrule", FDM)
        like = spec.resolve("fdm" if holes.allowance else "cnc", FDM)
        assert _sizes(got) == _sizes(like) and got.rules == holes
        round_bore = len(got.segments) == 1 and got.segments[0].shape == "circle" and got.slot is None
        assert got.teardrop == (holes.teardrop and round_bore)
        if spec.purpose == "nut_trap":
            assert any("a one-layer bridge" in line for line in got.lines) == holes.roof


@given(threads=threads, external=st.booleans(), name=st.sampled_from(["M6", "M10", "M12x1.25"]))
def test_a_processs_rules_alone_decide_its_threads(threads, external, name):
    kit = Kit(name="fz_threads", module="tests.fuzz.fz_threads",
              processes=(Process("fzthread", "a fuzz process", None, ("hole-edge",), threads=threads),))
    with registry.registered(kit), using(FDM):
        form = metric(name).form(external, process="fzthread", profile=FDM)
        assert (form.clearance > 0) == threads.printed and (form.tolerance is None) == threads.printed
        tapped = hole.tapped(M10)
        if threads.modelled:
            assert tapped.resolve("fzthread", FDM).thread is not None
            with pytest.raises(HoleError):
                hole.tapped(M10, modelled=False).resolve("fzthread", FDM)
        else:
            assert tapped.resolve("fzthread", FDM).thread is None
