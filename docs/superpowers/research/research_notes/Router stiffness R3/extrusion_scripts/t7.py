import sys; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build import profile, dump
P5 = dict(W=20, s=6, t=2, c=12, k=4, st=1.5, bore=4.2, R=1.0)
P6 = dict(W=30, s=8, t=2, c=16.5, k=6, st=2.0, bore=6.8, R=2.0)
for bt in (2, 3, 3.5, 4):
    for cv in (None, 15.6):
        try:
            fs = profile(2, 2, **P5, bw=8.0, centre_void=cv, bt=bt); a = sum(f.area for f in fs)
            print("4040 bt", bt, "cv", cv, len(fs), "A %.1f err %.1f%%" % (a, 100*(a-472)/472))
        except Exception as e: print("4040", bt, cv, "ERR", e)
for bt in (2, 3, 4, 5, 6):
    for jh in (False, True):
        try:
            fs = profile(1, 2, **P6, corner_hole=(4.2, 11.6), bw=13.0, bt=bt, joint_holes=jh); a = sum(f.area for f in fs)
            print("3060 bt", bt, "jh", jh, len(fs), "A %.1f err %.1f%%" % (a, 100*(a-592)/592))
        except Exception as e: print("3060", bt, "ERR", e)
