"""Does aicad's walls-and-infill section (kernel/sections.py region, E1) take OCCT's silently wrong inward offset of a
round outline with an off-centre square hole (repro_makeoffset_refusals.py case F)? Read-only use of aicad.

A disc r20 with a 4 x 4 square hole at (3, 2), walls 0.5mm: the core should be the r19.5 disc less the 5 x 5 grown
hole (GeomAbs_Intersection joins: sharp), 1194.59 - 25.00 = 1169.59mm2.
Run: cd <worktree> && uv run python "<probes>/pocket_width/probe_sections_core.py"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from repro_makeoffset_refusals import circle, face, rect  # noqa: E402

from aicad.kernel import sections  # noqa: E402

f = face(circle(20), rect(4, 4, 3, 2, hole=True))
core = sections._core(f, 0.5)
print("sections._core loops (area, sign):", [(round(a, 3), s) for a, _c, _S, s in core] if core else core)
sec = sections.region(f, (0.0, 0.0, 1.0), walls_t=0.5, phi=0.3)
print("region: kind", sec.kind, "core", getattr(sec, "core", None), "area", round(sec.area, 3),
      "area_eff", round(sec.area_eff, 3))
area = 3.141592653589793 * 400 - 16
core_true = 3.141592653589793 * 19.5 ** 2 - 25
print("expected area", round(area, 3), "area_eff with the true core:",
      round(core_true * 0.3 + (area - core_true), 3))
