"""The printed part of the pegboard screwdriver rack (the intake, options and the whole design are in the main part,
parts/pegboard_holder.py): a plate against the board, a shelf with six holes for the shafts, two hooks and two
lower pegs through the board's holes. Handles up and shafts down through the shelf, the biggest shaft 8mm and the
handles about 30mm across (given); FDM, PETG (given).

Staying on: it hangs on two hooks and rests on two lower pegs, in a column of the board each, 6 holes (152.4mm)
apart. Each hook is a peg through a hole with a leg dropping 4mm behind the board, so it cannot slide off toward
you; each lower peg is a straight peg in the hole an inch below with 0.6mm of play, so the holder cannot lift the
4mm a hook needs to free itself (a screwdriver's friction pulls up, not out). To take it off, tilt the shelf's
front down to draw the lower pegs out, then lift the hooks off; it mounts the same way in reverse, hooks first.

How it prints (designing-for-fdm): standing on one end, the 0.5mm-chamfered L profile (plate and shelf) on the bed
(print_direction +y in project.toml), the layers stacking along the row. Why: the pegs and hooks bend in the x-z
plane, which then lies in every layer, so they carry the weight along the layers and not across them (a print
flat on its back would stand the pegs across the layers). The pegs' and legs' section is flat-sided with a point
down the print whose sides are under 45deg (no overhang); the screwdriver holes are teardrops with their points up
the print (+y, sideways in use). The cost is a tall print, 228.6mm on a 38 x 38mm foot: print it with a brim,
slowly (the compare of the zigzag option, options/zigzag.py, is 152.4mm tall on a 63 x 38mm foot).

Sizes: pegs 5mm tall and 4.3mm thick in the board's 6.35mm hole, 5.83mm across their corners; holes the 8mm
shaft plus the project's 0.3mm clearance, 8.3mm; handles 30mm on a 38.1mm pitch, 8.1mm apart.

Departures from a skill's convention, and why: designing-for-fdm asks for a 1mm fillet at inside corners on the
load path; the pegs' roots lie inside the board's holes with only 0.3mm clearance around them, so they have none
(a fillet would not go through the hole): the shelf-to-plate corner takes 3mm, and the pegs' root stress is a check
below. Bill of materials: nothing bought in."""
import math

from aicad import Chamfer, Datum, Extrude, Length, Part, Sketch, check, fit, inch, min_wall, mm

PEG_H = 5 * mm  # a peg's height in the board's hole: its flats
PEG_BACK = 1.5 * mm  # its flat +y side, behind the axis
PEG_TIP = 2.8 * mm  # its 45deg point toward -y, down the print


def teardrop(d):
    """A round hole d across with a 45deg pointed top along the sketch's +v: it prints without support."""
    r = d / 2
    c = r * math.sqrt(0.5)
    return (Sketch.path(start=(-c, c)).arc_to((c, c), through=(0 * mm, -r))
            .line_to((0 * mm, r * math.sqrt(2))).close())


def bar_section(h, tip, back):
    """A peg's section along x, drawn on a frame with u = -y, v = z: flats at v = +-h/2, a flat +y side
    `back` behind the axis, and a point `tip` toward -y (down the print) whose sides are under 45deg from the print
    direction, so it needs no support."""
    return Sketch.polygon(points=[(tip, 0 * mm), (0 * mm, h / 2), (-back, h / 2), (-back, -h / 2), (0 * mm, -h / 2)])


def leg_section(w, tip, back):
    """A hook leg's section along z, drawn on a frame with u = -x, v = y: flats at u = +-w/2, the same point down
    the print."""
    return Sketch.polygon(points=[(0 * mm, -tip), (w / 2, 0 * mm), (w / 2, back), (-w / 2, back), (-w / 2, 0 * mm)])


class Holder(Part):
    process = "fdm"
    material = "petg"
    shaft: Length = 8 * mm  # the biggest shaft (given)
    handle: Length = 30 * mm  # the handles' diameter (given)
    pitch: Length = 38.1 * mm  # between the screwdrivers, along the row: 1.5in (assumed)
    plate: Length = 5 * mm  # the plate against the board
    shelf_t: Length = 12 * mm  # the shelf the handles stand on
    corner: Length = 3 * mm  # the fillet where the shelf meets the plate
    board_t: Length = 0.125 * inch  # the pegboard's thickness (assumed: 1/8in hardboard)
    board_hole: Length = 0.25 * inch  # the board's holes (given)
    grid: Length = 1 * inch  # the board's hole pitch (given)
    gap_back: Length = 1 * mm  # the leg's inner face behind the board's back: room for a thicker board
    drop: Length = 4 * mm  # the leg below the hook's peg
    lap: Length = 0.5 * mm  # the peg's end into the leg's cap
    peg_h: Length = PEG_H
    peg_tip: Length = PEG_TIP
    peg_back: Length = PEG_BACK
    leg_w: Length = 5 * mm  # the leg, along x
    weight: float = 1.5  # the screwdrivers' weight in kg (assumed)

    def layout(self):
        """The numbers build() and checks() share. The shelf's holes as (x, y), the hook columns' y."""
        n = 6
        hole_x = self.plate + self.handle / 2 + 1.5 * mm
        row_lo = self.shelf_t / 2
        holes = [(hole_x, (i - (n - 1) / 2) * self.pitch) for i in range(n)]
        return dict(holes=holes, cols=[-3 * self.grid, 3 * self.grid], hole_d=fit(self.shaft, "clearance"),
                    depth=hole_x + self.handle / 2 + 1.5 * mm, width=n * self.pitch,
                    row_lo=row_lo, row_hi=row_lo + self.grid, height=row_lo + self.grid + self.peg_h / 2 + 4 * mm)

    def build(self):
        L = self.layout()
        hole_d, depth, width, row_lo, row_hi, height = (L[k] for k in ("hole_d", "depth", "width", "row_lo", "row_hi",
                                                                      "height"))
        # drawn on a plane square to y (n -y, u +x, v +z), half the width to +y, so the extrude along -y is centred
        self.side_plane = Datum.frame(at=(0 * mm, width / 2, 0 * mm), normal="-y")
        self.body = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((depth, 0 * mm), key="underside")
            .line_to((depth, self.shelf_t), key="front")
            .line_to((self.plate, self.shelf_t), key="shelf_top").fillet(self.corner)
            .line_to((self.plate, height), key="plate_front")
            .line_to((0 * mm, height), key="head")
            .close(key="back")
            .on(self.side_plane),
            width)
        # the shelf's top: n +z, u +x, v +y, at (0, 0, shelf_t); each hole sits on it by its own (x, y)
        self.shelf_plane = Datum.frame(at=(0 * mm, 0 * mm, self.shelf_t), normal="+z")
        for i, (x, y) in enumerate(L["holes"]):
            self.add(f"hole_{i}", Extrude(teardrop(hole_d).on(self.shelf_plane, offset=(x, y)),
                                          self.shelf_t + 1 * mm, cut=True))
        # the pegs: a bar through the board's hole (from the plate's back, x = 0, so nothing stands on its underside
        # but the cap's edge), a cap behind the board and a leg below it that hooks the board's back
        leg_x = self.board_t + self.gap_back + self.leg_w / 2  # the leg's centre, behind the board
        bar_len = self.board_t + self.gap_back + self.lap
        peg_len = self.board_t + 3 * mm
        for j, y in enumerate(L["cols"]):
            self.add(f"hook_plane_{j}", Datum.frame(at=(0 * mm, y, row_hi), normal="-x"))
            self.add(f"hook_bar_{j}", Extrude(bar_section(self.peg_h, self.peg_tip, self.peg_back).on(
                getattr(self, f"hook_plane_{j}")), bar_len))
            self.add(f"cap_plane_{j}", Datum.frame(at=(-leg_x, y, row_hi + self.peg_h / 2), normal="-z"))
            self.add(f"hook_cap_{j}", Extrude(leg_section(self.leg_w, self.peg_tip, self.peg_back).on(
                getattr(self, f"cap_plane_{j}")), self.peg_h))
            self.add(f"leg_plane_{j}", Datum.frame(at=(-leg_x, y, row_hi - self.peg_h / 2), normal="-z"))
            self.add(f"hook_leg_{j}", Extrude(leg_section(self.leg_w, self.peg_tip, self.peg_back).on(
                getattr(self, f"leg_plane_{j}")), self.drop))
            self.add(f"peg_plane_{j}", Datum.frame(at=(0 * mm, y, row_lo), normal="-x"))
            self.add(f"peg_{j}", Extrude(bar_section(self.peg_h, self.peg_tip, self.peg_back).on(
                getattr(self, f"peg_plane_{j}")), peg_len))
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.body.end)  # the face on the bed, against elephant's foot
        self.port("shelf", self.body.side["shelf_top"], load="down")  # the handles rest on it
        self.port("back", self.body.side["back"], load="+x")  # the board holds the plate's back
        for j in range(len(L["cols"])):
            seat = getattr(self, f"hook_bar_{j}").side[3]  # the flat underside, side[3] of the peg's section
            self.port(f"hook_seat_{j}", seat, load="up")  # the hole's lower edge holds the hook up
            self.port(f"peg_seat_{j}", getattr(self, f"peg_{j}").side[3], load="up")
            self.port(f"hook_lock_{j}", getattr(self, f"hook_leg_{j}").side[3], load="-x")  # the board's back stops it

        # in the assembly (parts/pegboard_holder.py) the pegs rest on the holes' round lower edges, a line under the
        # lint's 1mm2 slab, and the legs stand gap_back behind the board's back until the holder is pulled away
        for j in range(len(L["cols"])):
            self.allow("load-unsupported", on=getattr(self, f"hook_seat_{j}"),
                       reason="the hook rests on the board hole's round lower edge: a line contact the slab test misses")
            self.allow("load-unsupported", on=getattr(self, f"peg_seat_{j}"),
                       reason="the peg rests on the board hole's round lower edge: a line contact the slab test misses")
            self.allow("load-unsupported", on=getattr(self, f"hook_lock_{j}"),
                       reason="the leg stands gap_back (1mm) behind the board's back, and bears only when the holder "
                              "is pulled off the board")

    def checks(self):
        L = self.layout()
        hole_d, depth = L["hole_d"], L["depth"]
        near, far = min(x for x, _ in L["holes"]), max(x for x, _ in L["holes"])  # the holes nearest and farthest out
        # a peg's corners: its section's farthest point from the axis, and the hole's room for it
        reach = math.hypot(self.peg_back / mm, self.peg_h / mm / 2)
        r_hole = self.board_hole / mm / 2
        lift = 2 * math.sqrt(r_hole ** 2 - (self.peg_back / mm) ** 2) - self.peg_h / mm  # play a lower peg gives
        # root bending: the weight on two hooks, 1mm over the board's back face, in a section of the peg's 5mm
        # height and 4.3mm thickness (a rectangle: the point adds a little)
        force = self.weight * 9.81 / 2
        thick = (self.peg_tip + self.peg_back) / mm
        stress = 6 * force * (self.board_t / mm + 1) / (thick * (self.peg_h / mm) ** 2)
        yield min_wall()
        yield check("the 8mm shaft (given) goes through its hole with 0.2mm or more to spare",
                    hole_d - self.shaft >= 0.2 * mm)
        yield check("the 30mm handles (given) stand 5mm or more apart (fingers, typical)",
                    self.pitch - self.handle >= 5 * mm)
        yield check("a handle clears the plate by 1mm or more", near - self.handle / 2 - self.plate >= 1 * mm)
        yield check("the shelf has 2mm or more of material in front of each hole",
                    depth - far - hole_d / 2 >= 2 * mm)
        yield check("a peg goes through the board's 1/4in hole with the project's 0.3mm clearance to spare",
                    2 * reach <= self.board_hole / mm - 0.3)
        yield check("the hooks and lower pegs are on the board's 1in grid (rows an inch apart, columns whole inches)",
                    abs((L["row_hi"] - L["row_lo"]) / self.grid - 1) < 1e-6
                    and all(abs(c / self.grid - round(c / self.grid)) < 1e-6 for c in L["cols"]))
        yield check("a lower peg stops the holder lifting by half a hook's drop or more (so the hooks stay hooked)",
                    lift <= self.drop / mm / 2)
        yield check("a hook's leg stands behind the board with room for a board 1mm thicker (hardboard 3 to 3.4mm)",
                    self.gap_back >= 0.5 * mm)
        yield check("the pegs' root bending stress under the screwdrivers' weight (assumed 1.5kg, on two hooks) is "
                    "under 15MPa, a third of PETG's typical 50MPa along the layers", stress < 15)


__main_part__ = Holder
