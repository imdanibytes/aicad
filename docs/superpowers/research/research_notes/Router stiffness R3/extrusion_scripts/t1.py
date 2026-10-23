import sys; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build import profile, dump
for st in (1.0, 1.5, 2.0, 2.5):
    fs = profile(1, 1, 20, 6, 2, 12, 4, st, 4.2, 1.0)
    print("2020 st", st, "faces", len(fs), "A", round(sum(f.area for f in fs), 2))
for st in (1.5, 2.0):
    fs = profile(1, 1, 30, 8, 2, 16.5, 6, st, 6.8, 2.0, corner_hole=(4.2, 11.6))
    print("3030 st", st, "faces", len(fs), "A", round(sum(f.area for f in fs), 2))
