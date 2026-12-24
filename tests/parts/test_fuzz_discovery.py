"""Fuzzing W2's discovery (spec §13.4, pure): every refusal names its fix.

- A mount aicad refuses (any row, fixing, process, wall and slot) says why and names what to do instead: a catalogue row
  that takes it, a fix= to give, or the feature to add (a thicker boss, a pocket); never a bare "no".
- Every catalogue row says where its sizes come from (TIE_SLOT, with none of its own, too)."""
import re

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.wiring import CLIPS, TIES
from aicad.kits.wiring import clip_rules as clr

FIXES = re.compile("|".join([*map(re.escape, CLIPS), r"fix=", r"boss", r"thicker", r"pocket", r"a screw base",
                             r"an adhesive", r"a T-slot clip", r"a bought clip"]))


@given(st.sampled_from(sorted(CLIPS)), st.sampled_from([None, "adhesive", "screw", "both"]),
       st.sampled_from(["fdm", "cnc", "sls"]), st.floats(0.0, 40.0), st.sampled_from([None, 6.0, 8.0, 10.0]),
       st.sampled_from(sorted(TIES)))
def test_every_refused_mount_names_its_fix(name, fix, process, wall, slot, tie):
    spec = CLIPS[name]
    plan = clr.mount_plan(spec, fix, TIES[tie] if spec.family == "tie_slot" else None, process, wall, slot=slot,
                          allowance=0.2, bundle=9.0)
    if plan.refused is None:
        assert plan.words, (name, fix, process, wall, slot)  # what it cut, said
        return
    reason, _, fix_text = plan.refused.rpartition(": ")
    assert reason and FIXES.search(fix_text), plan.refused


@pytest.mark.parametrize("name", sorted([*CLIPS, *TIES]))  # a finite list: every row, not a sample of it (T9 m8)
def test_every_catalogue_row_names_its_source(name):
    item = CLIPS.get(name) or TIES[name]
    assert item.source_text, name
