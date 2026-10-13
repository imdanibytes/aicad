"""A seeded random sweep of island pockets (the shape class OCCT-048 bites), built with aicad, read by the width
methods: the narrowest width by b, c2, d (truth: the smallest gap between the island and a wall), and the
inward offsets' refusals (a1u: the unified floor face, a3: the slice's cavity face, a3l: a3 with not-done-after-done
read as collapse), each with Arc and Intersection joins.

Families (60 parts, seed 20261013):
  A  a W x H rectangular pocket (sharp) with a w x h rectangular island anywhere inside it, every gap >= 1mm;
  B  an R round pocket with an r round island off its centre by e (gap R - r - e >= 1mm);
  C  an R round pocket with a w x h rectangular island at its centre (a circle outline round a polygonal hole).
Truth for A: the smallest of the island's four gaps to the walls; B: R - r - e; C: the largest circle about the
island's corner, R - sqrt((w/2)^2 + (h/2)^2) (the gap at the island's corner, a reflex corner facing the bore's wall).

Run: cd <worktree> && uv run --with shapely python "<probes>/pocket_width/fuzz_pw.py"
"""
import json
import math
import random
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection  # noqa: E402

from aicad import Box, Cylinder, Extrude, Part, Sketch, mm  # noqa: E402
from aicad.kernel.evaluate import evaluate  # noqa: E402
from aicad.kernel.faces import FaceKey  # noqa: E402

import lib_pw as L  # noqa: E402
import methods_pw as M  # noqa: E402

SEED = 20261013


def make(kind, p):
    class Fz(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.plate = Box(120 * mm, 120 * mm, 15 * mm)
            if kind == "A":
                self.pocket = Extrude(Sketch.rect(p["W"] * mm, p["H"] * mm).on(self.plate.top), 6 * mm, cut=True)
                self.island = Box(p["w"] * mm, p["h"] * mm, 6 * mm).at(p["x"] * mm, p["y"] * mm, 9 * mm)
            elif kind == "B":
                self.pocket = Extrude(Sketch.circle(p["R"] * mm).on(self.plate.top), 6 * mm, cut=True)
                self.island = Cylinder(p["r"] * mm, 6 * mm).at(p["e"] * mm, 0 * mm, 9 * mm)
            else:
                self.pocket = Extrude(Sketch.circle(p["R"] * mm).on(self.plate.top), 6 * mm, cut=True)
                self.island = Box(p["w"] * mm, p["h"] * mm, 6 * mm).at(0 * mm, 0 * mm, 9 * mm)
    return Fz()


def cases(rng):
    out = []
    for _ in range(20):
        W, H = rng.uniform(20, 80), rng.uniform(20, 80)
        w, h = rng.uniform(4, W - 2), rng.uniform(4, H - 2)
        x = rng.uniform(-(W - w) / 2 + 1, (W - w) / 2 - 1)
        y = rng.uniform(-(H - h) / 2 + 1, (H - h) / 2 - 1)
        gaps = [W / 2 - (x + w / 2), (x - w / 2) + W / 2, H / 2 - (y + h / 2), (y - h / 2) + H / 2]
        out.append(("A", dict(W=round(W, 3), H=round(H, 3), w=round(w, 3), h=round(h, 3), x=round(x, 3), y=round(y, 3)),
                    None))
    for _ in range(20):
        R = rng.uniform(10, 50)
        r = rng.uniform(2, R - 3)
        e = rng.choice([0.0, rng.uniform(0, R - r - 1)])
        out.append(("B", dict(R=round(R, 3), r=round(r, 3), e=round(e, 3)), None))
    for _ in range(20):
        R = rng.uniform(15, 50)
        w = rng.uniform(4, 1.4 * R - 2)
        h = rng.uniform(4, math.sqrt(max(16.0, (2 * R - 2) ** 2 - w * w)))
        out.append(("C", dict(R=round(R, 3), w=round(w, 3), h=round(h, 3)), None))
    return out


def truth(kind, p):
    if kind == "A":
        W, H, w, h, x, y = (p[k] for k in "WHwhxy")
        return min(W / 2 - (x + w / 2), (x - w / 2) + W / 2, H / 2 - (y + h / 2), (y - h / 2) + H / 2)
    if kind == "B":
        return p["R"] - p["r"] - p["e"]
    return p["R"] - math.hypot(p["w"] / 2, p["h"] / 2)


def main():
    rng = random.Random(SEED)
    rows = []
    for i, (kind, p, _) in enumerate(cases(rng)):
        t0 = time.perf_counter()
        try:
            built = evaluate(make(kind, p))
        except Exception as ex:
            rows.append(dict(i=i, kind=kind, p=p, error=f"build {type(ex).__name__}: {ex}"))
            continue
        shape = built.local_body.shape
        table = built.local_body.table.faces
        tags = [(f, tuple(sorted({type(t.feature).__name__ for t in table.get(FaceKey(f), ())})))
                for f in L.faces(shape)]
        body = L.Body(f"fz{i}", shape, tags)
        d = np.array((0.0, 0.0, 1.0))
        floors = [(f, h) for f, h in L.floor_faces(body, d) if abs(h - 9.0) < 1e-6]
        if not floors:
            rows.append(dict(i=i, kind=kind, p=p, error="no floor"))
            continue
        f0 = floors[0][0]
        sl, cav, frame, is_open = L.cavity_at(body, d, 12.0, L.point_on_face(f0))
        clf, efm = L.Classifier(shape), L.edge_face_map(shape)
        walls = M.wall_faces(sl, cav)
        rec = dict(i=i, kind=kind, p=p, truth=truth(kind, p))
        rec["c2"], _ = L.narrowest_chord(cav)
        rec["b"], _ = M.width_b(body, d, walls, (9.0, 15.0), clf, efm)
        rec["d"] = M.width_d(body, d, walls, clf)
        uf = M.unified(shape)
        ufl = [g for g in L.faces(uf) if L.surface_type(g) == M.GeomAbs_Plane
               and float(L.plane_normal(g) @ d) > 1 - 1e-9 and abs(float(L.face_props(g)[1] @ d) - 9.0) < 1e-6]
        occ = M.occ_cavity_face(sl, frame.bounds, np.asarray(cav.representative_point().coords[0]))
        for jn, join in (("arc", GeomAbs_Arc), ("int", GeomAbs_Intersection)):
            for name, face, lenient, rr in (("a1u", ufl[0] if ufl else None, False, False), ("a3", occ, False, False),
                                            ("a3l", occ, True, False), ("a3r", occ, True, True)):
                if face is None:
                    rec[f"{name}_{jn}"] = "no face"
                    continue
                lo, hi = L.bounds(face)
                st, v, rf = M.offset_survival(face, join, float(np.max(hi - lo)) / 2 + 1, lenient=lenient,
                                              retry_reversed=rr)
                rec[f"{name}_{jn}"] = st if st != "ok" else round(v, 4)
        rec["t"] = time.perf_counter() - t0
        rows.append(rec)
        print(json.dumps(rec), flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results/fuzz.json").write_text(json.dumps(rows, indent=1))
    # summary
    print("\nnarrowest width, correct within max(0.05mm, 1%):")
    for kind in "ABC":
        rs = [r for r in rows if r["kind"] == kind and "truth" in r]
        line = [f"family {kind} ({len(rs)} parts):"]
        for m in ("b", "c2", "d"):
            good = sum(1 for r in rs if r[m] is not None and abs(r[m] - r["truth"]) <= max(0.05, 0.01 * r["truth"]))
            none = sum(1 for r in rs if r[m] is None)
            line.append(f"{m} {good} correct, {len(rs) - good - none} wrong, {none} none")
        print("  " + "; ".join(line))
        for m in ("a1u_arc", "a1u_int", "a3_arc", "a3_int", "a3l_arc", "a3l_int", "a3r_arc", "a3r_int"):
            ref = sum(1 for r in rs if r.get(m) == "refused")
            print(f"    {m}: refused {ref} of {len(rs)}")
        # the offsets read the inscribed width (spec's definition): compare with it where it is known in closed form
        if kind == "B":
            wi = [(r, r["p"]["R"] - r["p"]["r"] + r["p"]["e"]) for r in rs]  # the widest gap, opposite the offset
            for m in ("a3l_arc", "a3r_arc", "a3r_int"):
                good = sum(1 for r, t in wi if isinstance(r.get(m), float) and abs(r[m] - t) <= max(0.05, 0.01 * t))
                print(f"    {m}: inscribed width (R - r + e) right on {good} of {len(rs)}")
    errs = [r for r in rows if "error" in r]
    print(f"build or floor errors: {len(errs)}", [(r['i'], r['error'][:80]) for r in errs])


if __name__ == "__main__":
    main()
