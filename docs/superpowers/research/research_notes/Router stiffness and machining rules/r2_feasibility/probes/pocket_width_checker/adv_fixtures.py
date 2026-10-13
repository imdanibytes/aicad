"""Checker's adversarial fixtures for the pocket_width readers: shapes the investigator's 29 fixtures and 60-pocket
sweep do not contain (no wall parallel to x or y, two convex islands, a keyhole, a curved slot, a hexagon, a diamond
island, an island lower than the rim, a cross-drilled hole at the read level, and pockets with NO pair of facing walls:
a trapezoid and triangles). Built with aicad's API like the investigator's fixtures (process cnc, 6061).

Plates are Box(60, 40, 15): x in [-30, 30], y in [-20, 20], z in [0, 15]; pockets cut 6 from the top (floor z = 9)
unless stated. Truth by hand (formula in each comment):
- w_dn: the shortest double-normal chord (the investigator's definition, reflex corners with their normal cone);
- w_tool: the checker's reading of "the width the cutter is limited by" where it differs (see the notes);
- w_ins: the largest inscribed circle's diameter (the spec's offset definition) where computed;
- r: the smallest vertical inside-corner radius (0 = sharp);
- wall: the thinnest wall; undercut: whether any face is unreachable by the six-direction ray rule.
"""
import math

from aicad import Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, deg, mm, xyz


class _Cnc(Part):
    process = "cnc"
    material = "aluminium_6061"


# X01: a 30 x 12 pocket turned 30deg, its centre moved +6.704 in y, so one corner comes 0.6 from the +y face.
# max y of the turned rectangle = 15 sin30 + 6 cos30 = 12.696; + 6.704 = 19.400 -> wall 20 - 19.4 = 0.600 (a chord
# from the plate's +y face down to the corner edge: inside that concave-for-material edge's cone, so a double normal).
# w = 12 (the two long walls), r = 0. No wall parallel to x or y.
class X01RotatedNearEdge(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 12 * mm).on(self.plate.top, offset=(0 * mm, 6.704 * mm),
                                                               turn=30 * deg), 6 * mm, cut=True)


# X02: a 50 x 30 pocket with two r5 round islands at x = -8 and +8: the gap between the islands 16 - 10 = 6 (a double
# normal between two convex cylinders), to the y walls 15 - 5 = 10, to the x walls 25 - 13 = 12. w = 6, r = 0,
# wall = (60 - 50)/2 = 5 = (40 - 30)/2.
class X02TwoIslands(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(50 * mm, 30 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.isl_a = Cylinder(5 * mm, 6 * mm).at(-8 * mm, 0 * mm, 9 * mm)
        self.isl_b = Cylinder(5 * mm, 6 * mm).at(8 * mm, 0 * mm, 9 * mm)


# X03: a keyhole: an r10 circle at (-10, 0) and a 25 x 6 slot from x = -10 to 15. w = 6, r = 0 (the slot's square end),
# wall = 9 (the floor; the circle is 10 from the -x and y faces, the slot end 15 from +x).
class X03Keyhole(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.bowl = Extrude(Sketch.circle(10 * mm).on(self.plate.top, offset=(-10 * mm, 0 * mm)), 6 * mm, cut=True)
        self.slot = Extrude(Sketch.rect(25 * mm, 6 * mm).on(self.plate.top, offset=(2.5 * mm, 0 * mm)), 6 * mm,
                            cut=True)


# X04: a curved slot: the annular sector r8..r14 about (0, -6) from 30deg to 150deg with round ends r3 (centre-line
# radius 11). w = 6 (the two concentric walls, and each end's diameter), r = 3 (the ends), wall: the outer wall's top at
# y = -6 + 14 = 8 -> 12 to the +y face; the inner wall r8 about (0, -6) reaches y = -6 + 8 sin30 = -2 at its ends...
# the floor 9 is thinner than every side wall: wall = 9.
class X04CurvedSlot(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
        oy = -6.0

        def P(r, a_deg, cx=0.0, cy=oy):
            a = math.radians(a_deg)
            return ((cx + r * math.cos(a)) * mm, (cy + r * math.sin(a)) * mm)

        c150 = (11 * math.cos(math.radians(150)), oy + 11 * math.sin(math.radians(150)))
        c30_ = (11 * c30, oy + 11 * s30)
        path = (Sketch.path(start=P(14, 30)).arc_to(P(14, 150), center=(0 * mm, oy * mm))
                .arc_to(P(8, 150), center=(c150[0] * mm, c150[1] * mm))
                .arc_to(P(8, 30), center=(0 * mm, oy * mm), ccw=False)
                .arc_to(P(14, 30), center=(c30_[0] * mm, c30_[1] * mm)).close())
        self.slot = Extrude(path.on(self.plate.top), 6 * mm, cut=True)


# X05: a regular hexagon 20 across flats (flats at x = +-10, corners at y = +-11.547). w = 20, w_ins = 20, r = 0 (120deg
# corners), wall = min(floor 9, 20 - 11.547 = 8.453) = 8.453 (the +y face to the corner edge).
class X05Hexagon(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.polygon(6, across_flats=20 * mm).on(self.plate.top), 6 * mm, cut=True)


# X06: a 40 x 30 pocket with a diamond island (vertices (+-10, 0), (0, +-10)): the narrowest gap is from the island's
# top vertex to the y wall, 15 - 10 = 5 (a reflex vertex of the cavity to a wall); x: 20 - 10 = 10. w = 5, r = 0,
# wall = 5.
class X06DiamondIsland(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 30 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.island = Extrude(Sketch.polygon(points=[(10 * mm, 0 * mm), (0 * mm, 10 * mm), (-10 * mm, 0 * mm),
                                                     (0 * mm, -10 * mm)]).on(self.pocket.end), 6 * mm)


# X07: a 40 x 30 pocket 8 deep (floor z = 7) with a 16 x 10 island only 4 high (top z = 11). Two floors:
# z = 7: read at 9, the island in it: w = 10 (y gaps), depth 8; z = 11 (the island's top): read at 13, the open
# 40 x 30: w = 30, depth 4. r = 0, wall = 5.
class X07LowIsland(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 30 * mm).on(self.plate.top), 8 * mm, cut=True)
        self.island = Extrude(Sketch.rect(16 * mm, 10 * mm).on(self.pocket.end), 4 * mm)


# X08: a 30 x 16 pocket 8 deep (floor z = 7, read at z = 11) crossed by a Ø4 through hole along y at x = 0, z = 11 (the
# read level), drilled from the +y face. w = 16, r = 0, wall = 2.0 (the hole's top at z = 13 to the top face at 15).
class X08CrossHole(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 8 * mm, cut=True)
        self.side = Datum.frame(at=(0 * mm, 20 * mm, 0 * mm), normal="+y")
        self.cross = Holes(4 * mm, at=[xyz(x=0 * mm, z=11 * mm)]).through(self.side)


# X09: a trapezoid: x = -15 (20 wide) to x = 15 (6 wide). No two walls face each other except the two ends, 30 apart.
# w_dn = 30 (end to end). A cutter reaching the 6-wide end wall's middle: a disc tangent to it and inside both sides,
# r <= 90 / (30.806 - 7) = 3.780 -> w_tool = 7.56 (distance from (15 - r, 0) to the side through (15, 3) and (-15, 10)
# is (7 r + 90) / 30.806). r = 0 (four sharp corners), wall = 9.
class X09Trapezoid(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.polygon(points=[(-15 * mm, -10 * mm), (15 * mm, -3 * mm), (15 * mm, 3 * mm),
                                                     (-15 * mm, 10 * mm)]).on(self.plate.top), 6 * mm, cut=True)


# X10: a sharp triangle (-15, -10), (15, -10), (0, 12): no double normal at all (every corner convex for the cavity).
# w_dn = none; w_ins = 2 x area / s = 2 x 330 / 41.627 = 15.855. r = 0, wall = 8 (the apex at y = 12 to the +y face);
# the base at y = -10 is 10 from the -y face; floor 9.
class X10Triangle(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.polygon(points=[(-15 * mm, -10 * mm), (15 * mm, -10 * mm), (0 * mm, 12 * mm)])
                              .on(self.plate.top), 6 * mm, cut=True)


# X11: the same triangle, every corner filleted r3. Double normals: the apex fillet's top point to the base: the apex
# half-angle atan(15/22) = 34.29deg puts the fillet centre 3/sin(34.29deg) = 5.325 under the apex, its top normal point
# at y = 12 - 5.325 + 3 = 9.675: chord 19.675 down to y = -10. From each base fillet to the opposite leg: the altitude
# 2 x 330 / 26.627 = 24.787 less 3 (1/sin(27.86deg) - 1) = 3.420: 21.37. w_dn = 19.675 > w_ins = 15.855 (the fillets
# leave the inscribed circle alone). r = 3, wall: apex fillet top y = 9.675 -> 10.3 to the +y face; floor 9: wall 9.
class X11TriangleFillet(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        path = (Sketch.path(start=(-15 * mm, -10 * mm)).line_to((15 * mm, -10 * mm)).fillet(3 * mm)
                .line_to((0 * mm, 12 * mm)).fillet(3 * mm).close(fillet=3 * mm))
        self.pocket = Extrude(path.on(self.plate.top), 6 * mm, cut=True)


def P(floor, w_dn, r, depth, w_tool=None, w_ins=None, note=""):
    return dict(d=(0.0, 0.0, 1.0), floor=floor, w=w_dn, w_tool=w_tool, w_ins=w_ins, r=r, depth=depth, open=False,
                through=False, note=note)


ADV = {
    "X01_rotated_near_edge": (X01RotatedNearEdge, dict(pockets=[P(9, 12, 0, 6, w_ins=12)], wall=0.6, undercut=False)),
    "X02_two_islands": (X02TwoIslands, dict(pockets=[P(9, 6, 0, 6)], wall=5, undercut=False)),
    "X03_keyhole": (X03Keyhole, dict(pockets=[P(9, 6, 0, 6, w_ins=20)], wall=9, undercut=False)),
    "X04_curved_slot": (X04CurvedSlot, dict(pockets=[P(9, 6, 3, 6, w_ins=6)], wall=9, undercut=False)),
    "X05_hexagon": (X05Hexagon, dict(pockets=[P(9, 20, 0, 6, w_ins=20)], wall=8.453, undercut=False)),
    "X06_diamond_island": (X06DiamondIsland, dict(pockets=[P(9, 5, 0, 6)], wall=5, undercut=False)),
    "X07_low_island": (X07LowIsland, dict(pockets=[P(7, 10, 0, 8), P(11, 30, 0, 4, w_ins=30)], wall=5,
                                          undercut=False)),
    "X08_cross_hole": (X08CrossHole, dict(pockets=[P(7, 16, 0, 8, w_ins=16)], wall=2.0, undercut=False)),
    "X09_trapezoid": (X09Trapezoid, dict(pockets=[P(9, 30, 0, 6, w_tool=7.56)], wall=9, undercut=False)),
    "X10_triangle": (X10Triangle, dict(pockets=[P(9, None, 0, 6, w_tool=15.855, w_ins=15.855)], wall=8,
                                       undercut=False)),
    "X11_triangle_fillet": (X11TriangleFillet, dict(pockets=[P(9, 19.675, 3, 6, w_tool=15.855, w_ins=15.855)],
                                                    wall=9, undercut=False)),
}
