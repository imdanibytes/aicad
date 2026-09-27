"""Reproduces the known OpenCascade segfault (tests/kernel/test_known_crashes.py,
`FILLET_ON_THIN_SHELL`, found by fuzzing): a box shelled open at its right
face, then a fillet on the front face's edges with a radius equal to the
wall thickness. BRepFilletAPI_MakeFillet::Build segfaults. Build it only in
a worker process (aicad.client.WorkerClient)."""
from aicad import Box, Fillet, Part, Shell, mm

WALL = 1.856709161771454 * mm


class ThinShellFillet(Part):
    def build(self):
        self.body = Box(25.4 * mm, 10.000000000000002 * mm, 41.229577010335525 * mm)
        self.shell = Shell(self.body.right, WALL)
        self.round = Fillet(WALL, edges_of=self.body.front)
