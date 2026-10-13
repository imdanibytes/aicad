from aicad.parts import DragChain
from aicad.parts.frame_data import IGUS_08_CHAINS
from aicad import mm
print(list(IGUS_08_CHAINS))
for n, s in [("IGUS_08_20_R38",300),("IGUS_08_30_R48",300),("IGUS_08_10_R25",105),("IGUS_08_10_R48",80)]:
    if n not in IGUS_08_CHAINS: print(n,"missing"); continue
    c = DragChain(n, stroke=s*mm)
    sp=c.spec
    print(n, s, "L", c.length, "links", c.links, "r", sp.r, {k:getattr(sp,k) for k in ("inner_w","inner_h","outer_w","outer_h","bi","hi") if hasattr(sp,k)})
