import sys; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build import profile, dump
P5 = dict(W=20, s=6, t=2, c=12, k=4, st=1.5, bore=4.2, R=1.0)
P6 = dict(W=30, s=8, t=2, c=16.5, k=6, st=2.0, bore=6.8, R=2.0)
O = "/tmp/claude-0/r3-research/out/"
for bw in (8.25, 11.0, 13.0):
    for ch in (None, (4.2, 11.6)):
        fs = profile(1, 2, **P6, corner_hole=ch, bw=bw); a = sum(f.area for f in fs)
        print("3060 bw", bw, "ch", ch, len(fs), "A %.1f err %.1f%%" % (a, 100 * (a - 592) / 592))
fs = profile(2, 2, **P5, bw=9.0, centre_void=10.0); dump(fs, O + "try4040.json")
fs = profile(1, 2, **P6, bw=13.0); dump(fs, O + "try3060.json")
