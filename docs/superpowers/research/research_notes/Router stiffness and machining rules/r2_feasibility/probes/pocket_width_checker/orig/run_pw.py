"""Run every method on the fixtures or the router's machined parts and write results/<set>.json.

Run (from the worktree; shapely through uv's --with, not an aicad dependency):
  uv run --with shapely python "<probes>/pocket_width/run_pw.py" fixtures [names...]
  uv run --with shapely python "<probes>/pocket_width/run_pw.py" router [names...]
  uv run --with shapely python "<probes>/pocket_width/run_pw.py" router-holes   # hole floors read too
"""
import json
import math
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import numpy as np  # noqa: E402
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection  # noqa: E402

import lib_pw as L  # noqa: E402
import methods_pw as M  # noqa: E402

JOINS = (("arc", GeomAbs_Arc), ("int", GeomAbs_Intersection))
SKIP_HOLES = True
RAYS = [None]


def clock():
    return time.perf_counter()


def pocket_record(body, d, h, floors, sl, cav, frame, is_open, clf, efm, through=False):
    d = np.asarray(d, float)
    rec = dict(d=list(d), floor=round(h, 4), read=round(sl.h, 4), open=bool(is_open), through=through,
               area=round(cav.area, 3), times={}, status={})
    lo, hi = L.tight_extent_along(body.shape, d)
    rec["depth"] = round(hi - h, 4) if not through else round(hi - lo, 4)
    band = (h, hi) if not through else (lo, hi)
    all_walls = M.wall_faces(sl, cav)
    walls = [f for f in all_walls if not body.is_hole_face(f)] if SKIP_HOLES else all_walls
    M.IGNORE[:] = [f for f, ft in body.tags if "Holes" in ft] if SKIP_HOLES else []
    rec["walls"] = len(walls)
    rec["hole_walls"] = sum(1 for f in all_walls if body.is_hole_face(f))
    # --- w (narrowest)
    t = clock()
    w, ch = L.narrowest_chord(cav, frame=frame if is_open else None, sl=sl if SKIP_HOLES else None, body=body)
    rec["times"]["c2"] = clock() - t
    rec["w_c2"] = w
    t = clock()
    try:
        wb, info = M.width_b(body, d, walls, band, clf, efm)
        rec["w_b"], rec["status"]["b"] = wb, info
    except Exception as ex:
        rec["w_b"], rec["status"]["b"] = None, f"raised {type(ex).__name__}: {ex}"
    rec["times"]["b"] = clock() - t
    t = clock()
    try:
        rec["w_d"] = M.width_d(body, d, walls, clf)
    except Exception as ex:
        rec["w_d"], rec["status"]["d"] = None, f"raised {type(ex).__name__}: {ex}"
    rec["times"]["d"] = clock() - t
    # --- w_ins
    if not is_open:
        from shapely import maximum_inscribed_circle
        t = clock()
        rec["w_ins_c1"] = 2 * maximum_inscribed_circle(cav, 1e-4).length
        rec["times"]["c1"] = clock() - t
    else:
        rec["w_ins_c1"] = None
    # a1: each floor face as in the body (the pocket reads the largest piece's survival)
    ubody = None
    for jn, join in JOINS:
        if not through:
            t = clock()
            vals, sts, refs = [], [], []
            for f in floors:
                lo_, hi_ = L.bounds(f)
                st, v, rf = M.offset_survival(f, join, float(np.max(hi_ - lo_)) / 2 + 1)
                sts.append(st)
                refs += rf
                if v is not None and st == "ok":
                    vals.append(v)
            rec[f"w_ins_a1_{jn}"] = max(vals) if vals and all(s == "ok" for s in sts) else None
            rec["status"][f"a1_{jn}"] = dict(pieces=len(floors), statuses=sts, refusals=len(refs),
                                             piece_values=[round(v, 4) for v in vals])
            rec["times"][f"a1_{jn}"] = clock() - t
            # a1u: after UnifySameDomain, the floor face holding the probe
            t = clock()
            if ubody is None:
                ubody = M.unified(body.shape)
            probe = L.point_on_face(floors[0])
            uf = None
            for g in L.faces(ubody):
                if L.surface_type(g) == M.GeomAbs_Plane and float(L.plane_normal(g) @ d) > 1 - 1e-9:
                    from OCP.BRepClass import BRepClass_FaceClassifier
                    from OCP.gp import gp_Pnt
                    from OCP.TopAbs import TopAbs_IN, TopAbs_ON
                    if BRepClass_FaceClassifier(g, gp_Pnt(*probe), 1e-6).State() in (TopAbs_IN, TopAbs_ON):
                        uf = g
                        break
            if uf is not None:
                lo_, hi_ = L.bounds(uf)
                tt = float(np.max(hi_ - lo_)) / 2 + 1
                st, v, rf = M.offset_survival(uf, join, tt)
                rec[f"w_ins_a1u_{jn}"] = v if st == "ok" else None
                rec["status"][f"a1u_{jn}"] = dict(status=st, refusals=len(rf))
                rec["times"][f"a1u_{jn}"] = clock() - t
                t = clock()
                st2, v2, rf2 = M.offset_survival(M.outer_face(uf), join, tt)
                rec[f"w_ins_a2_{jn}"] = v2 if st2 == "ok" else None
                rec["status"][f"a2_{jn}"] = dict(status=st2, refusals=len(rf2))
                rec["times"][f"a2_{jn}"] = clock() - t
            else:
                rec[f"w_ins_a1u_{jn}"] = rec[f"w_ins_a2_{jn}"] = None
                rec["status"][f"a1u_{jn}"] = "no unified floor found"
        # a3: the OCCT cavity region at the read level
        t = clock()
        fb = frame.bounds if hasattr(frame, "bounds") else None
        occ = M.occ_cavity_face(sl, fb, np.asarray(cav.representative_point().coords[0])) if fb else None
        rec["times"][f"a3_build"] = clock() - t
        if occ is not None and not is_open:
            t = clock()
            lo_, hi_ = L.bounds(occ)
            st, v, rf = M.offset_survival(occ, join, float(np.max(hi_ - lo_)) / 2 + 1)
            rec[f"w_ins_a3_{jn}"] = v if st == "ok" else None
            rec["status"][f"a3_{jn}"] = dict(status=st, refusals=len(rf))
            rec["times"][f"a3_{jn}"] = clock() - t
            t = clock()
            st, v, rf = M.offset_survival(occ, join, float(np.max(hi_ - lo_)) / 2 + 1, lenient=True)
            rec[f"w_ins_a3l_{jn}"] = v if st == "ok" else None
            rec["status"][f"a3l_{jn}"] = dict(status=st, refusals=len(rf))
            rec["times"][f"a3l_{jn}"] = clock() - t
            t = clock()
            st, v, rf = M.offset_survival(occ, join, float(np.max(hi_ - lo_)) / 2 + 1, lenient=True,
                                          retry_reversed=True)
            rec[f"w_ins_a3r_{jn}"] = v if st == "ok" else None
            rec["status"][f"a3r_{jn}"] = dict(status=st, refusals=len(rf))
            rec["times"][f"a3r_{jn}"] = clock() - t
        else:
            rec[f"w_ins_a3_{jn}"] = rec[f"w_ins_a3l_{jn}"] = rec[f"w_ins_a3r_{jn}"] = None
            rec["status"][f"a3_{jn}"] = "open" if is_open else "no occ face"
    # --- corners
    t = clock()
    try:
        r1, rs1 = M.corners_d1(body, d, walls, clf, efm, RAYS[0])
        rec["r_d1"], rec["r_d1_all"] = r1, sorted(set(round(x, 4) for x in rs1))
    except Exception as ex:
        rec["r_d1"], rec["status"]["d1"] = None, f"raised {type(ex).__name__}: {ex}"
    rec["times"]["d1"] = clock() - t
    t = clock()
    fb = frame.bounds
    occ = M.occ_cavity_face(sl, fb, np.asarray(cav.representative_point().coords[0]))
    if occ is not None:
        r2, rs2 = M.corners_d2(occ, d, fb if is_open else None, sl)
        rec["r_d2"], rec["r_d2_all"] = r2, sorted(set(round(x, 4) for x in rs2))
    else:
        rec["r_d2"] = None
    rec["times"]["d2"] = clock() - t
    t = clock()
    rc, rsc = M.corners_c(cav, frame_uv=fb if is_open else None)
    rec["r_c"], rec["r_c_all"] = rc, sorted(set(round(x, 3) for x in rsc))
    rec["times"]["c"] = clock() - t
    return rec


def pockets_of(body, skip_holes=True):
    out = []
    clf = L.Classifier(body.shape)
    efm = L.edge_face_map(body.shape)
    rays = L.Rays(body.shape)
    RAYS[0] = rays
    for d in L.DIRS:
        fl = [(f, h) for f, h in L.floor_faces(body, d, skip_holes) if L.reachable_floor(body, f, d, rays)]
        groups = {}
        for f, h in fl:
            hr = L.read_level(body, d, h)
            t = clock()
            sl, cav, frame, is_open = L.cavity_at(body, d, hr, L.point_on_face(f))
            ts = clock() - t
            if cav is None:
                continue
            key = (round(h, 4), round(cav.area, 2), tuple(np.round(cav.representative_point().coords[0], 3)))
            groups.setdefault(key, [f, h, [], sl, cav, frame, is_open, ts])
            groups[key][2].append(f)
        for key, (f, h, floors, sl, cav, frame, is_open, ts) in groups.items():
            rec = pocket_record(body, d, h, floors, sl, cav, frame, is_open, clf, efm)
            rec["times"]["slice"] = ts
            out.append(rec)
    # through cut-outs: material holes at mid-level spanning the part, not made by Holes
    for d in ((0.0, 0.0, 1.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)):
        lo, hi = L.tight_extent_along(body.shape, d)
        hm = (lo + hi) / 2
        sl = L.make_slice(body.shape, d, hm)
        if sl.material is None:
            continue
        geoms = list(sl.material.geoms) if hasattr(sl.material, "geoms") else [sl.material]
        from shapely.geometry import Polygon
        for g in geoms:
            for ring in g.interiors:
                hole = Polygon(ring)
                walls = M.wall_faces(sl, hole)
                if not walls or any(body.is_hole_face(f) for f in walls):
                    continue
                span = [L.tight_extent_along(f, d) for f in walls]
                if min(s[0] for s in span) > lo + 1e-3 or max(s[1] for s in span) < hi - 1e-3:
                    continue
                from shapely.geometry import box as sbox
                fr = sbox(*hole.buffer(5).bounds).exterior
                rec = pocket_record(body, d, hm, [], sl, hole, fr, False, clf, efm, through=True)
                out.append(rec)
    return out


def body_record(body):
    M.IGNORE[:] = []  # walls by holes count: a hole near an edge is a thin wall
    rec = dict(times={})
    clf = L.Classifier(body.shape)
    efm = L.edge_face_map(body.shape)
    rays = L.Rays(body.shape)
    t = clock()
    rec["wall_i"] = M.wall_i(body)
    rec["times"]["wall_i"] = clock() - t
    t = clock()
    rec["wall_b"], rec["wall_b_info"] = M.wall_b(body, clf, efm)
    rec["times"]["wall_b"] = clock() - t
    t = clock()
    rec["wall_c"], rec["wall_c_info"] = M.wall_c(body)
    rec["times"]["wall_c"] = clock() - t
    t = clock()
    rec["wall_r"] = M.wall_r(body, rays, efm, clf)
    rec["times"]["wall_r"] = clock() - t
    t = clock()
    bad = M.undercut_r(body, rays)
    rec["undercut_r"] = [dict(face=i, c=[round(x, 3) for x in c]) for i, c in bad]
    rec["times"]["undercut_r"] = clock() - t
    t = clock()
    badp, info = M.undercut_p(body, rays)
    rec["undercut_p"] = [dict(face=i, c=[round(x, 3) for x in c]) for i, c in badp]
    rec["undercut_p_info"] = info
    rec["times"]["undercut_p"] = clock() - t
    rec["faces"] = len(body.tags)
    rec["hole_faces"] = sum(1 for _, ft in body.tags if "Holes" in ft)
    return rec


def jsonable(x):
    if isinstance(x, dict):
        return {k: jsonable(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [jsonable(v) for v in x]
    if isinstance(x, (np.floating, np.integer)):
        return x.item()
    if isinstance(x, float) and math.isinf(x):
        return None
    return x


def main():
    global SKIP_HOLES
    which = sys.argv[1]
    names = sys.argv[2:] or None
    skip_holes = which != "router-holes"
    SKIP_HOLES = skip_holes
    bodies = L.load_fixtures(names) if which == "fixtures" else L.load_router(names)
    prior = {}
    if which == "router-pockets":  # pockets only; keep the body records of the last full router run
        prior = json.loads((HERE / "results/router.json").read_text())
    out = {}
    (HERE / "results").mkdir(exist_ok=True)
    for b in bodies:
        t0 = clock()
        pk = pockets_of(b, skip_holes)
        tp = clock() - t0
        br = prior[b.name]["body"] if b.name in prior else (body_record(b) if which != "router-holes" else {})
        out[b.name] = dict(pockets=pk, body=br, t_pockets=tp, t_total=clock() - t0, truth=b.truth)
        print(f"{b.name}: {len(pk)} pockets, pockets {tp:.2f}s, total {clock() - t0:.2f}s", flush=True)
        out_name = "router" if which == "router-pockets" else which
        (HERE / f"results/{out_name}.json").write_text(json.dumps(jsonable(out), indent=1, default=str))


if __name__ == "__main__":
    main()
