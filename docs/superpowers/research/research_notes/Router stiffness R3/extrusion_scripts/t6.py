import sys; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build import profile, dump
P5 = dict(W=20, s=6, t=2, c=12, k=4, st=1.5, bore=4.2, R=1.0)
for cv in (8, 11.3, 12.7, 14.1, 15.6, 16.0):
    fs = profile(2, 2, **P5, bw=8.0, centre_void=cv); a = sum(f.area for f in fs)
    print("4040 cv %.1f faces %d A %.1f err %.1f%%" % (cv, len(fs), a, 100*(a-472)/472))
fs = profile(2, 2, **P5, bw=8.0, centre_void=15.6); dump(fs, "/tmp/claude-0/r3-research/out/try4040b.json")
