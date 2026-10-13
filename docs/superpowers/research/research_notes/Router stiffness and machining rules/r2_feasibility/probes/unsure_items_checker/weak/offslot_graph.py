"""Checker for unsure_items claim 7: what the connection graph (aicad.kernel.connections.Graph, the graph frame_path
and holds walk, and R2's tip_ok loop would walk) says about the off-slot bracket and T-nut of parts/gantry_offslot.py,
which float 212mm off the 4040. The bracket is placed by joint(beam.slot_ny0, br_x.face_a, offset=...), the T-nut by
.on(beam.slot_ny0, offset=...). Read-only: builds the probe's assembly in memory.

    cd <worktree> && uv run python "<this file>"      (run from the weak/ copy's directory so `parts.` imports)
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.chdir(HERE)

from aicad import build  # noqa: E402
from aicad.kernel.connections import Graph  # noqa: E402
from aicad.profile import Profile  # noqa: E402

from parts.gantry_offslot import OffSlotBuilt  # noqa: E402

res = build(OffSlotBuilt(), Profile(process="cnc", material="aluminium_6061"))
g = Graph(res.built)
print("children:", ", ".join(sorted(g.kids)))
for a, b in (("beam", "br_x"), ("beam", "nut_x"), ("br_x", "nut_x"), ("beam", "br_l"), ("beam", "nut_l"),
             ("br_l", "nut_l"), ("br_l", "up_l"), ("br_x", "up_l")):
    link = g.link(a, b)
    what = []
    if link.screws:
        what.append(f"{len(link.screws)} screw(s)")
    if link.contacts:
        what.append(f"{len(link.contacts)} contact(s)")
    if link.touch is not None:
        what.append("touch")
    if link.jointed is not None:
        what.append(f"jointed ({link.jointed.how}; at {tuple(round(v, 1) for v in link.jointed.point)})")
    print(f"{a:>5} - {b:<6}: {'; '.join(what) or 'nothing'}")
print("neighbours of br_x:", g.neighbours("br_x"))
print("neighbours of nut_x:", g.neighbours("nut_x"))
