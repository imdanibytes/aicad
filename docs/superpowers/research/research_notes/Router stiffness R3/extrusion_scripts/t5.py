import sys; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build import profile, dump
P6 = dict(W=30, s=8, t=2, c=16.5, k=6, st=2.0, bore=6.8, R=2.0)
fs = profile(1, 2, **P6, corner_hole=(4.2, 11.6), bw=13.0); print(len(fs))
print(dump(fs, "/tmp/claude-0/r3-research/out/try3060.json"))
