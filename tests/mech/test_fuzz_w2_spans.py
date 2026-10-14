"""Fuzzing W2's proposals on a bench (spec §13.2): every offered proposal passes when applied. A still span of the
spindle's 9mm cable along a base, `run` mm long: over 250mm it fails with an offer (its clips on the base's top,
checked); pasted as offered, the span rule passes."""
import re

from hypothesis import given
from hypothesis import strategies as st

from aicad import build, mm, xyz
from aicad.parts import Cable, Clip

from tests.mech.test_w2_spans import Base, Run


@given(st.floats(255, 590))
def test_an_offered_proposal_passes_when_applied(run):
    rules = {c.name: c for c in build(type("Run", (Run,), {"run": run})()).checks}
    span = rules["cables_ok(sp): span"]
    assert not span.passed, span.message
    if not span.message.startswith("fix: add a clip"):
        return  # none offered, and the line says why
    xs = [float(x) for x in re.findall(r"at=xyz\(x=([-\d.]+)\*mm", span.message)]

    class Pasted(Run):
        def build(self):
            self.base = Base(run=self.run * mm)
            clips = []
            for k, x in enumerate(xs, start=1):
                setattr(self, f"sp_c{k}", Clip("HT_MB4A", on=self.base, face="+z", at=xyz(x=x * mm, y=0 * mm),
                                               along="x", fix="screw"))
                clips.append(getattr(self, f"sp_c{k}"))
            self.sp = Cable("CF10_4G15C", ends=(self.base.j, self.base.t), via=clips)

    after = {c.name: c for c in build(type("Pasted", (Pasted,), {"run": run})()).checks}
    assert after["cables_ok(sp): span"].passed, after["cables_ok(sp): span"].message
