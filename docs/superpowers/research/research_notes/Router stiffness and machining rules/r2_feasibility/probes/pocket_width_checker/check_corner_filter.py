"""Checker: the inside-corner reader d1 and its floor-edge ray filter.
(1) Without the filter (rays=None), does d1 read false sharp corners on the router's ZPlate and FootBracket open
    shelves, as pocket_width.md §4 says, and none with it?
(2) An open notch (a 20 x 10 pocket 6 deep running out of the plate's +x face): its two back corners are sharp
    vertical inside corners for a +z cutter. Does the filter drop them (the back wall is reached along its own normal
    through the open end)?
Run: cd <worktree> && uv run --with shapely python "<probes>/pocket_width_checker/check_corner_filter.py"
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "orig"))
sys.path.insert(0, str(HERE))
import numpy as np  # noqa: E402

import lib_pw as L  # noqa: E402
import methods_pw as M  # noqa: E402
from aicad import Box, Extrude, Part, Sketch, mm  # noqa: E402
from aicad.kernel.evaluate import evaluate  # noqa: E402
from aicad.kernel.faces import FaceKey, area, centroid, faces_of  # noqa: E402


def corners_of(body):
    clf = L.Classifier(body.shape)
    efm = L.edge_face_map(body.shape)
    rays = L.Rays(body.shape)
    out = []
    for d in L.DIRS:
        for f, h in L.floor_faces(body, d, True):
            if not L.reachable_floor(body, f, d, rays):
                continue
            hr = L.read_level(body, d, h)
            sl, cav, frame, is_open = L.cavity_at(body, d, hr, L.point_on_face(f))
            if cav is None:
                continue
            walls = [g for g in M.wall_faces(sl, cav) if not body.is_hole_face(g)]
            r0, rs0 = M.corners_d1(body, d, walls, clf, efm, None)
            r1, rs1 = M.corners_d1(body, d, walls, clf, efm, rays)
            out.append((tuple(int(x) for x in d), round(h, 2), is_open, r0, len(rs0), r1, len(rs1)))
    return sorted(set(out))


for b in L.load_router(["ZPlate__0", "FootBracket__0"]):
    print(b.name, "(d, floor, open, r no filter, #, r filter, #):")
    for row in corners_of(b):
        if row[3] is not None or row[5] is not None:
            print("   ", row)


class Notch(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.notch = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.plate.top, offset=(20 * mm, 0 * mm)), 6 * mm,
                             cut=True)


built = evaluate(Notch())
shape = built.local_body.shape
table = built.local_body.table.faces
faces = [{"centroid": list(centroid(f)), "area": area(f),
          "features": sorted({type(t.feature).__name__ for t in table.get(FaceKey(f), ())})} for f in faces_of(shape)]
nb = L.Body("notch", shape, L.tagged_faces(shape, faces), None)
print("open notch x 10..30, y -5..5, 6 deep (truth for a +z cutter: two sharp back corners, r = 0):")
for row in corners_of(nb):
    print("   ", row)
