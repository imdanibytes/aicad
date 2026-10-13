import math
from aicad import mm
from aicad.parts import DragChain
from aicad.parts.frame_data import CHAINS
for name, stroke in (("IGUS_08_20_R38", 300), ("IGUS_08_30_R48", 300), ("IGUS_08_40_R48", 300), ("IGUS_08_10_R25", 105), ("IGUS_08_10_R28", 105)):
    c = DragChain(name, stroke=stroke*mm)
    print(name, stroke, "L", c.length, "links", c.links, "runs at ends", c.runs(stroke/2*mm), c.runs(-stroke/2*mm), "bend_h", c.spec.bend_h)
c = DragChain("CHAIN_10X15_R18", stroke=105*mm, pitch=15*mm); print("generic", c.length)
# d_max at 5d
for r in (18,25,28,38,48): print("R", r, "dmax 5d", r/5, "7.5d", r/7.5)
# slots
cab = {"Zmotor CF10 4x0,5": 7.0, "spindle CF10 4G1,5": 9.0, "probe CF9 3x0,14": 4.0}
slots = {k: d + max(0.1*d, 1) for k, d in cab.items()}
print(slots, sum(slots.values()))
hi=15
ks=list(cab)
for i in range(len(ks)):
    for j in range(i+1,len(ks)):
        print(ks[i], ks[j], cab[ks[i]]+cab[ks[j]], "<= 1.2hi", 1.2*hi, cab[ks[i]]+cab[ks[j]] <= 1.2*hi)
area = sum(math.pi*d*d/4 for d in cab.values()); print("fill area", area, "of 30x15", area/450, "of 40x15", area/600)
# loop resistance
for A, rho in ((0.5,39.0),(0.75,26.0),(1.5,13.3)):
    for L in (1.0,1.5,2.0):
        R = 2*L*rho/1000
        print(f"A {A} L {L}m loop {R:.3f} ohm; at 2.8A drop {2.8*R:.2f} V; at 10.4A {10.4*R:.2f} V ({10.4*R/48*100:.1f}% of 48V); vs 0.9 ohm winding {R/0.9*100:.0f}%")
print("DC52 input current at 48V", 500/48)
# in-chain offset band
for d in (4.0,5.5,7.0,9.0): e=(15-d)/2; print("d",d,"e",e,"pi*e",math.pi*e)
