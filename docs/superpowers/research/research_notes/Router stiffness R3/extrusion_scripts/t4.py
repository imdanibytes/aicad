import sys; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build import profile, dump
P5 = dict(W=20, s=6, t=2, c=12, k=4, st=1.5, bore=4.2, R=1.0)
fs = profile(2, 2, **P5, bw=9.0, centre_void=10.0); print(len(fs), type(fs[0]))
print(dump(fs, "/tmp/claude-0/r3-research/out/try4040.json"))
