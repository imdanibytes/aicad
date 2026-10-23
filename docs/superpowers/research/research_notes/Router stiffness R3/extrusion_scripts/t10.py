import sys; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build import profile
for st in (2.0, 3.0, 4.0, 5.0):
    for R in (2.0,):
        try:
            fs = profile(1, 1, 40, 8, 4.5, 20, 7.75, st, 6.8, R); a = sum(f.area for f in fs)
            print("item40 st", st, len(fs), "A %.1f err %.1f%%" % (a, 100*(a-916)/916))
        except Exception as e: print(st, "ERR", e)
