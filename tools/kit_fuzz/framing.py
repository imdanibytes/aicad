"""Verify actual timber vertices in a frame defined independently by the requested endpoints."""

from itertools import product
from random import Random

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.TopAbs import TopAbs_VERTEX
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad import Assembly, build, mm
from aicad.cards import timber
from aicad.kits import framing


def main(seed=734, cases=24):
    rng = Random(seed)
    stock = timber.metric(47, 100)

    class Frame(Assembly):
        def build(self):
            self.joist = framing.member(start, end, spec=stock, up=up)

    for i in range(cases):
        a = np.array([rng.randint(-500, 500) for _ in range(3)])
        d = np.array([rng.randint(-1500, 1500) for _ in range(3)])
        d[i % 3] = rng.choice([-1, 1]) * rng.randint(200, 1500)
        if i % 2:
            d[(i + 1) % 3] = d[(i + 2) % 3] = 0
        up = tuple(int(j == (i + 1) % 3) for j in range(3))
        start, end = [tuple(int(v) * mm for v in point) for point in (a, a + d)]
        ctx = seed, i, start, end, up
        result = build(Frame())
        assert result.ok, (ctx, str(result))
        length = np.linalg.norm(d)
        z = d / length
        y = np.cross(z, up)
        y /= np.linalg.norm(y)
        basis = np.column_stack((np.cross(y, z), y, z))
        shape = result.built.children["joist"].body.shape
        vertices = TopExp_Explorer(shape, TopAbs_VERTEX)
        corners = []
        while vertices.More():
            p = BRep_Tool.Pnt_s(TopoDS.Vertex(vertices.Current()))
            corners.append((np.array(p.Coord()) - a) @ basis)
            vertices.Next()
        expected = np.array(list(product((-50, 50), (-23.5, 23.5), (0, length))))
        distance = np.linalg.norm(np.array(corners)[:, None] - expected, axis=2)
        assert max(distance.min(axis=0).max(), distance.min(axis=1).max()) < 1e-6, ctx


if __name__ == "__main__":
    main()
