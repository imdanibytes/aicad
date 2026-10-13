"""R2 feasibility, unsure item 1: what aicad's EndMill(insert=) accepts for a Carbide 3D #201 in the ERM11 today
(master 09de6b39). Read-only: calls aicad.parts.tool_data.stickout and builds nothing.

    cd <worktree> && uv run python "<this file>"
"""
from aicad.core.units import mm
from aicad.parts.data import PartError
from aicad.parts.tool_data import C3D_201, ERM11, stickout

shank_l = C3D_201.oal.value - C3D_201.flute_l.value
print(f"#201: OAL {C3D_201.oal.value:.2f}, flutes {C3D_201.flute_l.value:.2f}, shank length {shank_l:.2f} mm")
print(f"ERM11: length {ERM11.length.value} mm ({ERM11.length.source.kind}: {ERM11.length.source.title}), "
      f"insert_min {ERM11.insert_min}")
print(f"default stickout: {stickout(C3D_201, ERM11).value:.2f} mm")
for ins in (5, 11.99, 12, 18, 25, 33, 44.45, 44.46):
    try:
        print(f"insert={ins:>6} mm -> stickout {stickout(C3D_201, ERM11, ins * mm).value:.2f} mm (accepted)")
    except PartError as e:
        print(f"insert={ins:>6} mm -> refused: {e.message[:160]}")
