import sys; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build import profile
P5 = dict(W=20, s=6, t=2, c=12, k=4, st=1.5, bore=4.2, R=1.0)
P6 = dict(W=30, s=8, t=2, c=16.5, k=6, st=2.0, bore=6.8, R=2.0, corner_hole=(4.2, 11.6))
for name, n, P, A in (("2040", (1, 2), P5, 324), ("2080", (1, 4), P5, 605), ("4040", (2, 2), P5, 472), ("3060", (1, 2), P6, 592)):
    for bw in (None, 8.0, 9.0):
        for cv in ((None,) if name != "4040" else (None, 6.0, 8.0, 10.0)):
            try:
                fs = profile(*n, **P, bw=bw, centre_void=cv)
                a = sum(f.area for f in fs)
                print(name, "bw", bw, "cv", cv, "faces", len(fs), "A %.1f" % a, "err %.1f%%" % (100 * (a - A) / A))
            except Exception as e:
                print(name, bw, cv, "ERR", e)
