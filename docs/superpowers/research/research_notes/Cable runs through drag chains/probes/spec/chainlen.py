from aicad import mm
from aicad.parts import DragChain
from aicad.parts.frame_data import IGUS_08_CHAINS
print(sorted(IGUS_08_CHAINS))
for name, stroke in (("IGUS_08_30_R48", 600), ("IGUS_08_20_R48", 600), ("IGUS_08_30_R48", 300), ("IGUS_08_10_R25", 105), ("IGUS_08_20_R38", 300)):
    c = DragChain(name, stroke=stroke * mm)
    s = c.spec
    print(name, stroke, "L", c.length, "links", c.links, "pitch", s.pitch, "K", getattr(s, "k", None), "r", s.r, "hi", s.inner_h, "Bi", s.inner_w, "outer", s.outer_w, s.outer_h)
