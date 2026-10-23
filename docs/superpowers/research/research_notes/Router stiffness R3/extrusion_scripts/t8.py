import sys; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build import profile, dump
P5 = dict(W=20, s=6, t=2, c=12, k=4, st=1.5, bore=4.2, R=1.0)
for bt in (2, 3, 3.5):
    for cv in ((12.0, 0), (13.0, 0)):
        fs = profile(2, 2, **P5, bw=8.0, centre_void=cv, bt=bt); a = sum(f.area for f in fs)
        print("4040 bt", bt, "cv", cv, len(fs), "A %.1f err %.1f%%" % (a, 100*(a-472)/472))
fs = profile(2, 2, **P5, bw=8.0, centre_void=(12.0, 0), bt=3.5); dump(fs, "/tmp/claude-0/r3-research/out/try4040c.json")
