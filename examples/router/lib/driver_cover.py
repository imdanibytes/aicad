"""The enclosure redesign (2026-11-16): the driver bay's lid, for the router in a closed cabinet (`Router.bays =
"covered"`). The three DM556T drivers stand on the base's right, open to chips, their terminals (+x) on the channel to
the LRS-350; this is a 1mm DX51D steel lid bent from one blank over their terminal side and that channel, like the left
bay's cover (`lib/bay_cover.py`), on four 6061 posts in the channel. World coordinates (placed at the origin).

Where it can go (read off the model, 2026-11-16): the table (Y's plate) sweeps over x -170 to 170 with its underside at
z 66; the drivers are x 130 to 205.5, z 0 to 34; the right upright (x 229.7 to 244.7) and its foot brackets stand from
y 100 back, the LRS-350 (x 248 to 278) from y -130 to -15, the channel's two clips (n1, n2) at x 231 to 259. A cover
over the whole bay fits (x 127 to 228, its top at z 60, 6mm under the table: tried first, turns passed) but cannot
come off: no y of the table's travel clears it (the table's 340mm over the bay's 365mm), +x runs into the right upright
after 2mm and -x into its own posts, so reach could not take it off for the drivers' screws without the table off. The
honest alternative: a lid over the part of the bay the table never covers, x 171 to 228 and y -256 to 109, 1mm past
the table's edge, its top at z 60, lifted straight off; under the table the drivers' own closed cases, and the table
over them, are the cover. Its four walls come down to a foot at z 36: the left one 2mm over the drivers' cases (on
their tops' line, nothing crosses it), the others over every cable into or out of the bay (the eleven crossings read
off the cables' solved paths: the steps', the feeds' and Y's motor cable through the right wall at z 12.8 to 25.9, X's
motor cable at 27 the highest, 29.75 to its top; Y's step cable through the front at 11.7, Y's motor cable through the
back at 7.5), none through its top. The gap under the front, right and back feet is closed by a brush strip
(`BRUSHES`: bristles down to the base, the cables through them anywhere along it, so no notch is cut and a re-routed
cable needs none), bought, its holder clipped on the foot's edge; the bristles and the holder are not modelled (a body
there would read as a cable's collision). Each brushed foot is an entry the enclosure reads (`DriverCover.entries`,
and a port at its middle).

The air: a perforated field in the right wall, facing +x, where the cabinet's filtered intake (in its right wall) blows
in across the drivers' terminals; it leaves through the brushes and the vents in the top over the drivers. The lid
never meets the table (the router's turns over the three axes reads it)."""
from aicad import *
from aicad import hole
from aicad.kits import sheet
from lib.stage import tap

DCOVER_X = (171 * mm, 228 * mm)      # its walls' outer faces (world x): 1mm past the table's edge, short of the upright
DCOVER_Y = (-256 * mm, 109 * mm)     # (world y)
DCOVER_TOP = 60 * mm                 # its top's outer face
DCOVER_FOOT = 36 * mm                # its walls' feet: 2mm over the drivers' cases, over every cable (29.75mm the top)
DCOVER_T = 1 * mm
# the posts (world x, y): each a Ø10 column 1.5mm clear of every cable and of the drivers, in the channel between
# their terminals and the right wall (the gaps read off the solved cables: at x 217 from y -249 to -236, at x 220 from
# -215 to -167, -63 to -52 and 24 to 64)
DPOSTS = ((217 * mm, -242 * mm), (220 * mm, -190 * mm), (220 * mm, -58 * mm), (220 * mm, 44 * mm))
POST_D = 10 * mm
# the vents: the right wall's field, facing +x (its middle along y, its size along y and z), and one in the top over
# each driver's terminal end (each centre x, y and size)
RIGHT_VENT = (-73.5 * mm, (300 * mm, 12 * mm))
TOP_VENTS = {"vent_y": ((189 * mm, -191 * mm), (26 * mm, 90 * mm)),
             "vent_z": ((189 * mm, -71.5 * mm), (26 * mm, 90 * mm)),
             "vent_x": ((189 * mm, 48 * mm), (26 * mm, 90 * mm))}
VENT_D, VENT_PITCH = 4 * mm, 7 * mm
# the brushed feet: each wall's foot (the side it faces), its length (world: along y for the right wall, along x for
# the front and back) and the cables read through it; the left wall's foot stands on the drivers' cases' line, unbrushed
BRUSHES = {"right": ("+x", DCOVER_Y[1] - DCOVER_Y[0],
                     ("z_cable", "x_cable", "y_cable", "y_feed", "z_feed", "x_feed", "z_step", "x_step")),
           "front": ("-y", DCOVER_X[1] - DCOVER_X[0], ("y_step",)),
           "back": ("+y", DCOVER_X[1] - DCOVER_X[0], ("y_cable",))}
BRUSH_SOURCE = ("a brush strip with a self-gripping holder for 1 to 2mm sheet, nylon bristles (assumed: the common "
                "cabinet cable-entry strip, e.g. a KSS or Hellermann brush grommet strip, not read)")


class DriverCover(Part):
    """The driver bay's lid (see the module), 1mm DX51D steel, bent from one blank: its top, its four walls bent down
    24mm with closed (overlap) corners. In the top: a clearance hole over each post (an M4x10 into it) and a vent
    field over each driver's terminal end; in the right wall a vent field facing +x. Under the front, right and back
    walls' feet a brush strip (bought). `entries`: (name, its port, its length, the side it faces, the cables through
    it), the enclosure's to read."""

    process = "sheet"
    material = "steel"
    designation = "driver bay lid"

    def build(self):
        (x0, x1), (y0, y1) = DCOVER_X, DCOVER_Y
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        bend = 2 * DCOVER_T  # the walls' outer faces the bends' outside radius (r + t: 1t inside) past the top's edges
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, DCOVER_TOP - DCOVER_T), normal="+z")
        self.top = Extrude(Sketch.rect(x1 - x0 - 2 * bend, y1 - y0 - 2 * bend).on(self.plane, offset=xyz(x=cx, y=cy)),
                           DCOVER_T)
        h = DCOVER_TOP - DCOVER_FOOT
        self.left_wall = sheet.Flange(self.top.side["-u"], height=h, toward=self.top.start)
        self.right_wall = sheet.Flange(self.top.side["+u"], height=h, toward=self.top.start)
        self.front_wall = sheet.Flange(self.top.side["-v"], height=h, toward=self.top.start)
        self.back_wall = sheet.Flange(self.top.side["+v"], height=h, toward=self.top.start)
        self.corner_fl = sheet.Corner(self.front_wall, self.left_wall)
        self.corner_fr = sheet.Corner(self.front_wall, self.right_wall)
        self.corner_bl = sheet.Corner(self.back_wall, self.left_wall)
        self.corner_br = sheet.Corner(self.back_wall, self.right_wall)

        def on_top(x, y):
            return (x - cx, y - cy)

        self.posts = Holes(hole.clearance(M4), at=[on_top(x, y) for x, y in DPOSTS]).through(self.top.end)
        for name, ((vx, vy), size) in TOP_VENTS.items():
            setattr(self, name, sheet.Perforation(self.top.end, VENT_D, VENT_PITCH, size=size, at=on_top(vx, vy)))
        # the right wall's field, facing +x, on its outer face's plane
        mid_z = (DCOVER_TOP + DCOVER_FOOT) / 2
        self.right_face = Datum.frame(at=(x1, cy, mid_z), normal="+x")
        vy, size = RIGHT_VENT
        self.right_vent = Holes(VENT_D, DCOVER_T, at=_field(size, vy, mid_z)).through(self.right_face)
        # the brushed feet: a frame at each wall's foot, in its middle, normal out of the bay
        feet = {"right": (x1, cy), "front": (cx, y0), "back": (cx, y1)}
        self.entries = []
        for name, (out, length, cables) in BRUSHES.items():
            fx, fy = feet[name]
            frame = Datum.frame(at=(fx, fy, DCOVER_FOOT / 2), normal=out)
            setattr(self, f"{name}_foot", frame)
            self.port(f"{name}_brush", frame)
            self.entries.append((name, f"{name}_brush", length, out, cables))


def _field(size, along, mid):
    """The right wall's vent holes, staggered at VENT_PITCH over size (along y, along z), centred at y `along` and z
    `mid` on the wall's plane (normal +x: each hole given by its world y and z)."""
    (ly, lz), p = size, VENT_PITCH
    rows = int((lz - VENT_D) / (p * 0.866)) + 1
    out = []
    for r in range(rows):
        v = (r - (rows - 1) / 2) * p * 0.866
        shift = p / 2 if r % 2 else 0 * mm
        n = int((ly - VENT_D - shift) / p) + 1
        for i in range(n):
            u = along + (i - (n - 1) / 2) * p + shift / 2
            out.append(xyz(y=u, z=mid + v))
    return out


class DriverPost(Part):
    """One of the driver lid's four posts, 6061 round bar Ø10, from the base to the lid's top: an M4 tapped 10mm into
    each end (the lid's M4x10 down into its top, an M4x16 up through the base into its foot)."""

    process = "cnc"
    material = "aluminium_6061"
    designation = "driver lid post"

    def build(self):
        length = DCOVER_TOP - DCOVER_T
        self.body = Extrude(Sketch.circle(POST_D / 2), length)
        self.top_face = Datum.frame(at=(0 * mm, 0 * mm, length), normal="+z")
        self.foot_face = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.top_tap = Holes(*tap(M4, 10 * mm), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.top_face)
        self.foot_tap = Holes(*tap(M4, 10 * mm), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.foot_face)


__all__ = ["BRUSHES", "BRUSH_SOURCE", "DCOVER_FOOT", "DCOVER_T", "DCOVER_TOP", "DPOSTS", "DriverCover", "DriverPost"]
