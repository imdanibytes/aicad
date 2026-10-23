import sys, json; sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build import profile, dump
O = "/tmp/claude-0/r3-research/out/"
P5 = dict(W=20, s=6, t=2, c=12, k=4, st=1.5, bore=4.2, R=1.0)
P6 = dict(W=30, s=8, t=2, c=16.5, k=6, st=2.0, bore=6.8, R=2.0, corner_hole=(4.2, 11.6))
# item Profile 8 40x40: bisect the web thickness to A = 916 mm2
lo, hi = 4.0, 5.0
for _ in range(30):
    m = (lo + hi) / 2
    a = profile(1, 1, 40, 8, 4.5, 20, 7.75, m, 6.8, 2.0)[0].area
    lo, hi = (m, hi) if a < 916 else (lo, m)
print("item40 st fitted", round(m, 3))
jobs = {
 "HFS5-2020": profile(1, 1, **P5),
 "HFS5-2040": profile(1, 2, **P5, bw=8.0),
 "HFS5-2080": profile(1, 4, **P5, bw=8.0),
 "HFS5-4040": profile(2, 2, **P5, bw=8.0, centre_void=(12.0, 0), bt=3.5),
 "HFS6-3030": profile(1, 1, **P6),
 "HFS6-3060": profile(1, 2, **P6, bw=13.0, bt=5.0, joint_holes=False),
 "item-P8-40x40-familyfit": profile(1, 1, 40, 8, 4.5, 20, 7.75, round(m, 2), 6.8, 2.0),
}
for k, fs in jobs.items():
    print(k, len(fs), round(dump(fs, O + k + ".json"), 2))
json.dump({"item40_st": round(m, 2)}, open(O + "fit.json", "w"))
