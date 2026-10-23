"""F1 §3 prototype: every hole the router's machined parts' hole features give, against every hole in their B-rep.

    uv run python "docs/superpowers/research/research_notes/Fab pack/f1_feasibility/holes.py"

Features: `kernel.hole_checks.hole_axes` over each part's own `Holes` (spec-made and plain `Holes(d)`), in the part's
own frame. B-rep: the part's local body's cylindrical and conical faces that are concave (the void on the axis side)
and span at least half a turn (a fillet or a boss is not a hole), grouped coaxially (parallel within 1e-6, lines
within 0.01mm), each group its axis, its radii and its extent along the axis. A B-rep group is accounted for when a
feature's hole lies on its axis within 0.01mm; else it is listed with the features whose tool boxes (`Built.tools`)
contain it. Each feature hole's offset to its nearest B-rep axis is recorded (the 0.01mm question).
"""
import math
import time
from collections import defaultdict

import common
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder
from OCP.TopAbs import TopAbs_IN, TopAbs_REVERSED
from OCP.gp import gp_Pnt

from aicad.core.features import Holes
from aicad.kernel.faces import faces_of
from aicad.kernel.hole_checks import hole_axes
from aicad.process import process_of

TOL = 0.01


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def off_axis(p, origin, d):
    w = sub(p, origin)
    t = dot(w, d)
    return math.sqrt(max(0.0, dot(w, w) - t * t)), t


def brep_holes(shape):
    """[{axis origin, dir, radii, faces, span}] of the concave cylinder and cone faces, grouped coaxially."""
    classifier = BRepClass3d_SolidClassifier(shape)
    found = []
    for f in faces_of(shape):
        s = BRepAdaptor_Surface(f)
        kind = s.GetType()
        if kind not in (GeomAbs_Cylinder, GeomAbs_Cone):
            continue
        u0, u1, v0, v1 = BRepTools.UVBounds_s(f)
        span = u1 - u0
        if span < math.pi - 1e-6:
            continue  # a fillet's quarter, not a hole
        if kind == GeomAbs_Cylinder:
            c = s.Cylinder()
            ax, r = c.Axis(), c.Radius()
        else:
            c = s.Cone()
            ax, r = c.Axis(), c.RefRadius()
        o, d = ax.Location(), ax.Direction()
        origin, direction = (o.X(), o.Y(), o.Z()), (d.X(), d.Y(), d.Z())
        um, vm = (u0 + u1) / 2, (v0 + v1) / 2
        p = s.Value(um, vm)
        pt = (p.X(), p.Y(), p.Z())
        dist, t = off_axis(pt, origin, direction)
        foot = tuple(oo + t * dd for oo, dd in zip(origin, direction))
        radial = tuple((a - b) / dist for a, b in zip(pt, foot)) if dist > 1e-9 else (0, 0, 0)
        probe = tuple(a - min(0.05, dist / 4) * b for a, b in zip(pt, radial))  # just toward the axis
        classifier.Perform(gp_Pnt(*probe), 1e-7)
        concave = classifier.State() != TopAbs_IN
        if not concave:
            continue  # a boss, a shaft: material on the axis side
        ends = []
        for v in (v0, v1):
            q = s.Value(um, v)
            ends.append((q.X(), q.Y(), q.Z()))
        found.append({"origin": origin, "dir": direction, "r": dist, "kind": "cone" if kind == GeomAbs_Cone else "cyl",
                      "ends": ends, "span": span})
    groups = []

    def span_on(g, h):  # h's extent along g's axis
        ts = [off_axis(e, g["origin"], g["dir"])[1] for e in h["ends"]]
        return min(ts), max(ts)

    for h in found:  # coaxial and touching along the axis (within 0.01mm): one hole's bore, seat and cone
        for g in groups:
            if abs(abs(dot(g["dir"], h["dir"])) - 1) < 1e-6 and off_axis(h["origin"], g["origin"], g["dir"])[0] < TOL:
                lo, hi = span_on(g, h)
                if lo <= g["hi"] + TOL and hi >= g["lo"] - TOL:
                    g["faces"].append(h)
                    g["lo"], g["hi"] = min(g["lo"], lo), max(g["hi"], hi)
                    break
        else:
            g = {"origin": h["origin"], "dir": h["dir"], "faces": [h]}
            g["lo"], g["hi"] = span_on(g, h)
            groups.append(g)
    for g in groups:
        g["radii"] = sorted({round(f["r"], 3) for f in g["faces"]})
        ts = [g["lo"], g["hi"]]
        tmin = min(ts)
        g["point"] = tuple(o + tmin * d for o, d in zip(g["origin"], g["dir"]))  # one end of it on the axis
        g["length"] = max(ts) - tmin
    return groups


def feature_holes(built, profile):
    out = []
    for f in built.part.features:
        if not isinstance(f, Holes):
            continue
        try:
            axes = hole_axes(built, f)
        except Exception as err:  # noqa: BLE001 - a prototype: say so
            out.append({"feature": f.name, "error": str(err)})
            continue
        if f.spec is not None:
            spec = f.spec.resolve(process_of(built.part, profile).value, profile)
            d = [round(s.d, 3) for s in spec.segments]
            kind = f.spec.purpose
        else:
            d, kind = [round(2 * f.r, 3)], "plain"
        for a in axes:
            out.append({"feature": f.name, "index": a.index, "number": a.number, "point": a.point,
                        "dir": a.direction, "d": d, "kind": kind})
    return out


def tool_owner(built, point):
    """The features whose tool boxes (`Built.tools`, part frame) contain `point` (0.05mm grown)."""
    names = []
    for (feature, index), boxes in built.tools.items():
        for b in boxes:
            if all(b[i] - 0.05 <= point[i] <= b[i + 3] + 0.05 for i in range(3)):
                names.append(f"{type(feature).__name__}:{getattr(feature, 'name', feature)}"
                             + ("" if index is None else f"[{index}]"))
                break
    return names


def walk(b):
    for c in b.children.values():
        yield c
        yield from walk(c)


def main():
    res = common.router()
    profile = res.profile
    total_b, total_f, total_unlisted, worst = 0, 0, 0, (0.0, None)
    summary = []
    t0 = time.perf_counter()
    for b in walk(res.built):
        if b.children or b.local_body is None or b.part.kind == "tool":
            continue
        if process_of(b.part, profile).value != "cnc":
            continue
        groups = brep_holes(b.local_body.shape)
        feats = feature_holes(b, profile)
        matched = set()
        far = []
        sharing = defaultdict(list)
        for fh in feats:
            if "error" in fh:
                continue
            def along(g):  # the feature's mouth within the group's extent along the axis (its face's level)
                t = off_axis(fh["point"], g["origin"], g["dir"])[1]
                return g["lo"] - TOL <= t <= g["hi"] + TOL

            best = min(((off_axis(fh["point"], g["origin"], g["dir"])[0], i) for i, g in enumerate(groups)
                        if abs(abs(dot(g["dir"], fh["dir"])) - 1) < 1e-6 and along(g)), default=(math.inf, None))
            fh["offset"] = best[0]
            if best[0] < TOL:
                matched.add(best[1])
                sharing[best[1]].append(f"{fh['feature']}#{fh['number']}" + ("" if fh['index'] is None else f"[{fh['index']}]"))
                if best[0] >= worst[0]:
                    worst = (best[0], f"{b.part.path}.{fh['feature']}")
            else:
                far.append(fh)
        unlisted = [g for i, g in enumerate(groups) if i not in matched]
        by_feature = defaultdict(int)
        for fh in feats:
            by_feature[(fh["feature"], fh.get("kind"), tuple(fh.get("d", ())))] += 1
        total_b += len(groups)
        total_f += sum(1 for fh in feats if "error" not in fh)
        total_unlisted += len(unlisted)
        print(f"\n## {b.part.path} ({type(b.part).__name__}): B-rep holes {len(groups)}, feature holes "
              f"{sum(1 for fh in feats if 'error' not in fh)}, unlisted B-rep holes {len(unlisted)}")
        for (name, kind, d), n in by_feature.items():
            print(f"   feature {name}: {n} x {kind} d{list(d)}")
        for fh in feats:
            if "error" in fh:
                print(f"   feature {fh['feature']}: hole_axes failed: {fh['error'][:200]}")
        for i, names in sharing.items():
            if len(names) > 1:
                g = groups[i]
                print(f"   ONE B-REP AXIS, {len(names)} FEATURE HOLES: {', '.join(names)}: d{[round(2 * r, 2) for r in g['radii']]}"
                      f" along {tuple(round(c, 3) for c in g['dir'])}, {g['length']:.2f}mm long")
        for fh in far:
            print(f"   FEATURE HOLE OFF EVERY B-REP AXIS: {fh['feature']}[{fh['index']}] #{fh['number']} at "
                  f"{tuple(round(c, 3) for c in fh['point'])} (nearest {fh['offset']:.3f}mm)")
        for g in unlisted:
            p = tuple(round(c, 2) for c in g["point"])
            print(f"   UNLISTED: d{[round(2 * r, 2) for r in g['radii']]} along {tuple(round(c, 3) for c in g['dir'])}"
                  f" at {p}, {g['length']:.2f}mm long, {len(g['faces'])} face(s) "
                  f"({', '.join(sorted({f['kind'] for f in g['faces']}))}); tools there: "
                  f"{', '.join(tool_owner(b, g['point'])) or 'none'}")
        summary.append((b.part.path, len(groups), sum(1 for fh in feats if 'error' not in fh), len(unlisted)))
    print(f"\n[{time.perf_counter() - t0:.1f}s; {common.load()}]")
    print(f"TOTAL machined parts {len(summary)}: B-rep holes {total_b}, feature holes {total_f}, unlisted "
          f"{total_unlisted}; worst feature-to-B-rep axis offset among matches {worst[0]:.2e}mm ({worst[1]})")
    for row in summary:
        print("  ", row)


if __name__ == "__main__":
    main()
