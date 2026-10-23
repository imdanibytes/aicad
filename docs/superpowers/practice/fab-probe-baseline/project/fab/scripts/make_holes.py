"""Hole tables for each machined plate, from the STEP geometry (probe's script; aicad has no hole-table export)."""
import sys, os, csv
sys.path.insert(0, os.path.dirname(__file__))
from holes_from_step import holes, group
TAP = {2.5:("M3x0.5",3),3.3:("M4x0.7",4),4.2:("M5x0.8",5),5.0:("M6x1.0",6),6.8:("M8x1.25",8)}
CLR = {3.4:"M3",3.5:"M3",4.5:"M4",5.5:"M5",6.6:"M6"}
AX = "xyz"
def face_name(ax, end):  # ax index, end 'lo'/'hi'
    return ("-" if end=="lo" else "+")+AX[ax]
def classify(bb, da, P, segs):
    ax = max(range(3), key=lambda i: abs(da[i]))
    sgn = 1 if da[ax] > 0 else -1
    lo, hi = bb[ax], bb[ax+3]
    cones = [s for s in segs if isinstance(s[0], tuple)]
    segs = sorted([s for s in segs if not isinstance(s[0], tuple)], key=lambda s: s[1])
    if not segs:
        segs = cones; cones = []
    a = min(s[1] for s in segs); b = max(s[2] for s in segs)
    t_lo = abs(a-lo) < 0.05; t_hi = abs(b-hi) < 0.05
    perp = [i for i in range(3) if i != ax]
    pos = [P[i] for i in perp]
    rel = [P[i]-bb[i] for i in perp]
    dia = sorted({round(s[0]*2,2) for s in segs})
    depth = b-a
    d0 = round(segs[0][0]*2,2)
    entry = face_name(ax,"lo") if t_lo and not t_hi else face_name(ax,"hi") if t_hi and not t_lo else None
    through = t_lo and t_hi
    if through: entry = "both faces"
    if cones and len(segs) == 1:
        c = cones[0]; dsmall = round(segs[0][0]*2,2); dtop = round(2*c[0][1],2)
        a2 = min(a, c[1]); b2 = max(b, c[2])
        topside = face_name(ax,"lo") if c[1] < segs[0][1] else face_name(ax,"hi")
        return dict(axis=AX[ax], pos=pos, rel=rel, dia=f"{dsmall} thru + countersink {dtop} (90deg) ", kind=f"countersunk clearance for {CLR.get(dsmall,'?')} flat-head",
                    thread="", depth=round(b2-a2,2), entry=topside, through="yes", perp=perp)
    # counterbore: two segments, larger one at an end
    if len(segs) == 2 and round(segs[0][0]*2,2) != round(segs[1][0]*2,2):
        big = max(segs, key=lambda s: s[0]); small = min(segs, key=lambda s: s[0])
        dsmall = round(small[0]*2,2); dbig = round(big[0]*2,2)
        side = face_name(ax,"lo") if big[1] <= small[1] else face_name(ax,"hi")
        kind = f"counterbore for {CLR.get(dsmall,'?')} cap screw" if dsmall in CLR else "stepped bore"
        return dict(axis=AX[ax], pos=pos, rel=rel, dia=f"{dsmall} thru + cbore {dbig} x {round(big[2]-big[1],2)} deep",
                    kind=kind, thread="", depth=round(depth,2), entry=side, through="yes" if through else "no", perp=perp)
    d = d0
    if d in TAP:
        th, nom = TAP[d]
        if through:
            thread = f"{th} full depth"
        else:
            thread = f"{th} x {round(depth-0.5*nom,2)} (derived: drill depth - 0.5D)"
        return dict(axis=AX[ax], pos=pos, rel=rel, dia=f"{d} tap drill", kind="tapped" if entry or through else "tapped (ends inside the part)",
                    thread=thread, depth=round(depth,2), entry=entry or "see note", through="yes" if through else "no", perp=perp)
    if d in CLR:
        return dict(axis=AX[ax], pos=pos, rel=rel, dia=f"{d}", kind=f"clearance for {CLR[d]}", thread="", depth=round(depth,2),
                    entry=entry or "see note", through="yes" if through else "no", perp=perp)
    return dict(axis=AX[ax], pos=pos, rel=rel, dia=f"{d}", kind="bore / channel (not a fastener size)", thread="",
                depth=round(depth,2), entry=entry or "see note", through="yes" if through else "no", perp=perp)

def main(step, outdir):
    name = os.path.basename(step)[:-5]
    bb, segs = holes(step)
    rows = []
    for da, P, m in group(segs):
        r = classify(bb, da, P, m)
        rows.append(r)
    rows.sort(key=lambda r:(r['axis'], r['dia'], r['pos'][0], r['pos'][1]))
    p = os.path.join(outdir, name+".holes.csv")
    with open(p, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id","axis","u_name","u","v_name","v","u_rel_min_corner","v_rel_min_corner","dia_mm","kind","thread","depth_mm","opens_on","through"])
        for i,r in enumerate(rows,1):
            u,v = r['perp']
            w.writerow([f"H{i}", r['axis'], AX[u], round(r['pos'][0],2), AX[v], round(r['pos'][1],2),
                        round(r['rel'][0],2), round(r['rel'][1],2), r['dia'], r['kind'], r['thread'], r['depth'], r['entry'], r['through']])
    return name, bb, rows
if __name__ == "__main__":
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    for s in sys.argv[2:]:
        n, bb, rows = main(s, out)
        print(n, len(rows), [round(c,1) for c in bb])
