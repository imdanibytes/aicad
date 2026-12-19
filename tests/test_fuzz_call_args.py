"""Any keyword aicad's features do not take is a coded `bad-call-args` diagnostic at the user's line, naming what the
feature takes, never a raw `TypeError`.

    uv run pytest tests/test_fuzz_call_args.py --hypothesis-profile=fuzz
"""
import keyword

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Box, Cylinder, Holes, Part, build, mm

pytestmark = pytest.mark.fuzz

NAMES = st.from_regex(r"[a-z][a-z_]{0,10}", fullmatch=True).filter(
    lambda n: not keyword.iskeyword(n) and n not in {"depth", "at", "teardrop", "until", "diameter", "r", "h", "dx",
                                                     "dy", "dz", "align", "length", "width", "height"})


@settings(deadline=None)
@given(name=NAMES, which=st.sampled_from(["box", "cylinder", "holes"]))
def test_an_unknown_keyword_is_bad_call_args(name, which):
    class Bad(Part):
        def build(self):
            if which == "box":
                self.body = Box(10 * mm, 10 * mm, 10 * mm, **{name: 1})
            elif which == "cylinder":
                self.body = Cylinder(5 * mm, 10 * mm, **{name: 1})
            else:
                self.body = Box(10 * mm, 10 * mm, 10 * mm)
                self.h = Holes(2 * mm, at=[(0 * mm, 0 * mm)], **{name: 1}).through(self.body.top)

    result = build(Bad())
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert len(errors) == 1 and errors[0].code == "bad-call-args", errors
    assert f"argument '{name}'" in errors[0].message and "takes " in errors[0].message and errors[0].source, errors[0]
