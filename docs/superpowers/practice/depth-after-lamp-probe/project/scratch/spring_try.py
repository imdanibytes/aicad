from aicad import mm
from aicad.kits import mech
for d, D, n, ti in [(1.4, 14, 30, 90), (1.6, 16, 25, 80), (1.2, 12, 30, 100), (1.6, 14, 30, 100)]:
    s = mech.ExtensionSpec(d*mm, D*mm, n, initial_stress=ti)

    print(d, D, n, ti, "rate", s.rate, "free", s.free, "F0", s.initial, "longest", s.longest, "index", s.index)
    for c in s.checks():
        print("   ", c)
