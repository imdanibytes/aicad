"""Build every fixture in fixtures.py with aicad and dump its local body to fixtures_brep/<name>.brep, with a JSON
index of each face's feature tags (as dump_router_parts.py does for the router), so the method scripts read plain
B-rep. Prints each body's bounds, volume and planar floors, a sanity check of the fixture against its truth.

Run: cd <worktree> && uv run python "<probes>/pocket_width/dump_fixtures.py"
"""
import json
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
OUT = HERE / "fixtures_brep"
OUT.mkdir(exist_ok=True)

from OCP.BRepTools import BRepTools  # noqa: E402
from OCP.Bnd import Bnd_Box  # noqa: E402
from OCP.BRepBndLib import BRepBndLib  # noqa: E402

from aicad.kernel.evaluate import evaluate  # noqa: E402
from aicad.kernel.faces import FaceKey, area, centroid, faces_of, is_planar, plane_normal, volume  # noqa: E402

from fixtures import FIXTURES  # noqa: E402


def main():
    index = []
    for name, (cls, truth) in FIXTURES.items():
        t0 = time.time()
        try:
            built = evaluate(cls())
        except Exception as ex:  # report and carry on
            print(f"{name}: BUILD FAILED {type(ex).__name__}: {ex}")
            continue
        shape = built.local_body.shape
        BRepTools.Write_s(shape, str(OUT / f"{name}.brep"))
        table = built.local_body.table.faces
        faces = []
        floors = []
        for f in faces_of(shape):
            tags = table.get(FaceKey(f), ())
            c = centroid(f)
            faces.append({"centroid": [round(x, 4) for x in c], "area": round(area(f), 4),
                          "features": sorted({type(t.feature).__name__ for t in tags})})
            if is_planar(f):
                n = plane_normal(f)
                floors.append((tuple(round(x, 3) for x in n), round(c[0] * n[0] + c[1] * n[1] + c[2] * n[2], 3),
                               round(area(f), 2)))
        box = Bnd_Box()
        BRepBndLib.AddOptimal_s(shape, box, False, False)
        lo, hi = box.CornerMin(), box.CornerMax()
        bounds = [round(v, 3) for v in (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())]
        up = sorted({(h, a) for n, h, a in floors if n == (0.0, 0.0, 1.0)})
        print(f"{name}: {len(faces)} faces, volume {volume(shape):.2f}, bounds {bounds}, +z planar (h, area) {up} "
              f"[{time.time() - t0:.2f}s]")
        index.append({"name": name, "faces": faces, "bounds": bounds})
    (OUT / "index.json").write_text(json.dumps(index, indent=1))


if __name__ == "__main__":
    main()
