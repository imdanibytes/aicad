"""Checker: build the adversarial fixtures (adv_fixtures.py) with aicad, dump them with their face tags (as the
investigator's dump_fixtures.py does), then run the investigator's own readers on them (orig/run_pw.py pockets_of and
body_record, unchanged) and print each reading against the hand truth.

Run: cd <worktree> && uv run --with shapely python "<probes>/pocket_width_checker/adv_run.py" [names...]
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "orig"))
sys.path.insert(0, str(HERE))
OUT = HERE / "adv_brep"
OUT.mkdir(exist_ok=True)

from OCP.BRepTools import BRepTools  # noqa: E402

from aicad.kernel.evaluate import evaluate  # noqa: E402
from aicad.kernel.faces import FaceKey, area, centroid, faces_of  # noqa: E402

import lib_pw as L  # noqa: E402
import run_pw as R  # noqa: E402
from adv_fixtures import ADV  # noqa: E402


def dump(name, cls):
    built = evaluate(cls())
    shape = built.local_body.shape
    BRepTools.Write_s(shape, str(OUT / f"{name}.brep"))
    table = built.local_body.table.faces
    faces = []
    for f in faces_of(shape):
        tags = table.get(FaceKey(f), ())
        faces.append({"centroid": [round(x, 4) for x in centroid(f)], "area": round(area(f), 4),
                      "features": sorted({type(t.feature).__name__ for t in tags})})
    return shape, faces


def fmt(v):
    return "-" if v is None else (f"{v:.3f}" if isinstance(v, float) else str(v))


def main():
    names = sys.argv[1:] or None
    out = {}
    for name, (cls, truth) in ADV.items():
        if names and name not in names:
            continue
        t0 = time.time()
        try:
            shape, faces = dump(name, cls)
        except Exception as ex:  # noqa: BLE001
            print(f"{name}: BUILD FAILED {type(ex).__name__}: {ex}")
            continue
        body = L.Body(name, shape, L.tagged_faces(shape, faces), truth, "fixture")
        R.SKIP_HOLES = True
        pk = R.pockets_of(body, True)
        br = R.body_record(body)
        out[name] = dict(pockets=pk, body=br, truth=truth)
        print(f"== {name} ({time.time() - t0:.1f}s), truth: pockets "
              f"{[(p['floor'], p['w'], p.get('w_tool'), p.get('w_ins'), p['r']) for p in truth['pockets']]} "
              f"wall {truth['wall']} undercut {truth['undercut']}")
        for p in pk:
            print(f"   found d={p['d']} floor={p['floor']} read={p['read']} open={p['open']} depth={p['depth']}: "
                  f"w_c2={fmt(p['w_c2'])} w_b={fmt(p['w_b'])} w_d={fmt(p['w_d'])} w_ins_c1={fmt(p.get('w_ins_c1'))} "
                  f"a1u_arc={fmt(p.get('w_ins_a1u_arc'))} a3l_arc={fmt(p.get('w_ins_a3l_arc'))} "
                  f"r_d1={fmt(p.get('r_d1'))} r_d2={fmt(p.get('r_d2'))} r_c={fmt(p.get('r_c'))}")
        print(f"   body: wall_i={fmt(br['wall_i'])} wall_b={fmt(br['wall_b'])} wall_c={fmt(br['wall_c'])} "
              f"wall_r={fmt(br['wall_r'])} undercut_r={len(br['undercut_r'])} undercut_p={len(br['undercut_p'])}",
              flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results/adv.json").write_text(json.dumps(R.jsonable(out), indent=1, default=str))


if __name__ == "__main__":
    main()
