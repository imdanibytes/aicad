"""A handheld case for a small 2xAA gadget: a screen, two buttons, a USB-C socket and a slide switch.

Intake (given = from the request; assumed = mine):
- purpose: hold a 2xAA battery holder (58 x 32 x 15mm) and, over it, a 45 x 30 x 1.6mm board with a 0.96in OLED
  module (27 x 27 x 4mm, a 22 x 12mm window on its long axis, along the board's length: assumed), two 6x6mm
  tactile buttons (5mm to the cap tip, a 3.5mm round cap: assumed), a USB-C socket on a short edge and a slide
  switch on a long edge (given); as small as it sensibly can be (given);
- process: FDM, a 0.4mm nozzle, PETG (given); 0.2mm layers, 1.2mm minimum wall (project.toml);
- the board has no mounting holes (assumed: none were given), its USB-C shell stands 1.3mm past its edge
  (assumed: the housing-electronics example's), the slide switch is an 8.5 x 3.6 x 3.5mm edge part with a 3mm
  lever standing 1.8mm out of its body (assumed), the AA holder is a plain box, its open face down (assumed);
- fixings: two M2 x 6 thread-forming screws hold the lid; the battery door slides in grooves (M2 is not in the
  catalog: a Bolt of ISO 273's numbers);
- plain: nothing fancy (assumed).

Options considered, and why this one:
- the board on four posts on its hole pattern (the housing-electronics convention): not possible, the board has no
  holes and the holder fills its whole footprint, so there is nowhere beside it to stand a post. CHOSEN: a 3mm
  ledge round the battery pocket, a continuous standoff 1.8mm over the holder's top (room for solder tails),
  which is also the holder's stop from below. aicad compare of `standoff=1.8mm` and the skill's 3mm: 27.0 vs
  28.2mm tall, 61.3g vs 62.7g;
- a screwed battery door (4 M2 screws): needs a boss in each corner of the pocket, which the rectangular holder
  fills; it costs about 3.6mm on each end wall. CHOSEN: a door that slides into grooves in the long walls,
  flush with the bottom; it enters through a notch in the -x end wall and stops on the +x one. Not modelled: a
  detent, so the door is held by its 0.15mm fit alone (a gap to close by hand);
- one lid on a lip (the housing convention) over two shells split through the USB-C opening: one lid, so the
  opening is whole in the case's wall.

How it is built:
- Every part is modelled as assembled, z up from the base's bottom edge, and prints flipped ([fdm]
  print_direction -z): the base on its rim, the lid and the door on their outer faces, so no part has a
  support. Where a short flat shelf or roof remains (the ledge, the USB-C recess and opening, the switch slot,
  the pilots) it is allowed with its span as the reason.
- The stack (one place, `Stack`): door rail 0.8 + door 1.6 + holder 15 + 0.2 + standoff 1.8 + board 1.6 + OLED 4
  + 0.6 + lid 1.6 = 27.0mm.
- The base is a ring, open at the top and the bottom: no floor (the door is the floor), a ledge, four 45deg
  ribs that put the board 0.2mm off the long walls, two bosses for the lid's screws in the dead end of the case
  past the board (the holder is 58mm, the board 45), the USB-C wall thinned from inside to a 1.2mm web and cut
  by the Plug, and a slot for the switch's lever.
- The lid has a lip 0.2mm inside the walls, notched round the bosses, the switch and the socket; a window, two
  button holes, three feet that hold the board down and a stop that keeps the plug from pushing it along.
"""
from aicad import (USB_C, Assembly, Bolt, Box, Chamfer, Cut, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch,
                   check, gap, hole, joint, min_wall, mm, no_interference, screw_fits)
from aicad.kits.electronics import Plug

def ccw(points):
    """The polygon's points counterclockwise (a sketch refuses clockwise ones)."""
    xy = [(x / mm, y / mm) for x, y in points]
    area = sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1) in zip(xy, xy[1:] + xy[:1]))
    return list(points) if area > 0 else list(reversed(points))


M2 = Bolt(name="M2", d=2 * mm, head_d=3.8 * mm, head_h=1.3 * mm, nut_af=4 * mm, nut_h=1.6 * mm,
          clearances={"close": 2.2 * mm, "normal": 2.4 * mm, "loose": 2.6 * mm})

# the stack, z up from the base's bottom edge
RAIL = 0.8 * mm  # wall left under the door's groove
DOOR_T = 1.6 * mm
DOOR_TOP = RAIL + DOOR_T  # 2.4
HOLDER_H = 15 * mm
HOLDER_TOP = DOOR_TOP + HOLDER_H  # 17.4
LEDGE_UNDER = HOLDER_TOP + 0.2 * mm  # 17.6
BOARD_T = 1.6 * mm
OLED_H = 4 * mm
OLED_GAP = 0.6 * mm  # the lid's underside over the OLED; also leaves 1.2mm of wall over the USB-C recess


class Stack:
    """The heights that follow from the board's standoff (the board's underside above the holder's top): the
    ledge's top, the board's top, the USB-C socket's centre, and the rim where the lid's underside sits."""

    def __init__(self, standoff):
        self.seat = HOLDER_TOP + standoff  # 19.2 at 1.8mm
        self.board_top = self.seat + BOARD_T  # 20.8
        self.socket = self.board_top + 1.63 * mm  # the socket's centre
        self.rim = self.board_top + OLED_H + OLED_GAP  # 25.4
SW_X = -17.75 * mm  # the switch's and the buttons' place along the board, from its centre
BOARD_X = 6.2 * mm  # the board's centre in the case (its +x edge 0.5mm from the end wall)


class Holder(Part):
    process = "none"
    material = "holder_abs"
    length: Length = 58 * mm
    width: Length = 32 * mm
    height: Length = 15 * mm

    def build(self):
        self.body = Box(self.length, self.width, self.height)
        self.port("foot", self.body.bottom, load="up")
        self.port("roof", self.body.top)


class Pcb(Part):
    process = "none"
    material = "fr4"
    length: Length = 45 * mm
    width: Length = 30 * mm
    thickness: Length = BOARD_T

    def build(self):
        self.board = Box(self.length, self.width, self.thickness)
        top = self.board.top
        self.oled = Box(27 * mm, 27 * mm, 4 * mm).on(top, offset=(0.5 * mm, 0 * mm))
        self.btn_a = Box(6 * mm, 6 * mm, 3.4 * mm).on(top, offset=(SW_X, -9 * mm))
        self.plunger_a = Cylinder(1.75 * mm, 1.6 * mm).on(self.btn_a.top)
        self.btn_b = Box(6 * mm, 6 * mm, 3.4 * mm).on(top, offset=(SW_X, -1 * mm))
        self.plunger_b = Cylinder(1.75 * mm, 1.6 * mm).on(self.btn_b.top)
        self.switch = Box(8.5 * mm, 3.6 * mm, 3.5 * mm).on(top, offset=(SW_X, 13.2 * mm))
        self.lever = Box(3 * mm, 1.8 * mm, 1.5 * mm).on(top, offset=(SW_X, 15.9 * mm), lift=1 * mm)
        self.socket = Box(7.4 * mm, 8.94 * mm, 3.26 * mm).on(top, offset=(20.1 * mm, 0 * mm))
        self.mouth = Datum.frame(at=(23.8 * mm, 0 * mm, self.thickness + 1.63 * mm), normal="+x")
        self.port("underside", self.board.bottom, load="up")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.right)
        self.port("edge_xp", self.board.right)
        self.port("edge_yp", self.board.back)
        self.port("oled_top", self.oled.top)


class Base(Part):
    """The case: a ring open at the top and the bottom, a ledge round the battery pocket for the board."""

    wall: Length = 2 * mm
    cav_l: Length = 58.4 * mm
    cav_w: Length = 32.4 * mm
    standoff: Length = 1.8 * mm  # the board's underside above the holder's top
    ledge_w: Length = 3 * mm
    under: Length = LEDGE_UNDER  # the ledge's underside
    rib_h: Length = 4 * mm

    def build(self):
        st = Stack(self.standoff)
        self.seat_z, H = st.seat, st.rim
        L, D = self.cav_l + 2 * self.wall, self.cav_w + 2 * self.wall
        self.body = Box(L, D, H)
        self.window = Extrude(Sketch.rect(self.cav_l - 2 * self.ledge_w, self.cav_w - 2 * self.ledge_w)
                              .on(self.body.top), H, cut=True)
        self.pocket = Extrude(Sketch.rect(self.cav_l, self.cav_w).on(self.body.bottom), self.under, cut=True)
        self.upper = Extrude(Sketch.rect(self.cav_l, self.cav_w).on(self.body.top), H - self.seat_z, cut=True)
        self.allow("potential-overhang", on=self.upper,
                   reason="the ledge's top is a 3mm shelf off the wall, a short overhang (under the 10mm bridge rule)")
        # the door's grooves, from the -x face along the long walls
        self.end = Datum.frame(at=(-L / 2, 0 * mm, 0 * mm), normal="-x")
        y0 = self.cav_w / 2
        pts = [(y0 - 0.2 * mm, RAIL), (y0, RAIL), (y0 + 0.8 * mm, RAIL + 0.8 * mm), (y0 + 0.8 * mm, DOOR_TOP + 0.2 * mm),
               (y0 - 0.2 * mm, DOOR_TOP + 0.2 * mm)]
        self.groove_a = Extrude(Sketch.polygon(points=ccw([(-y, z) for y, z in pts])).on(self.end), L - self.wall,
                                cut=True)
        self.groove_b = Extrude(Sketch.polygon(points=ccw([(y, z) for y, z in pts])).on(self.end), L - self.wall,
                                cut=True)
        # the door's way in through the -x end wall
        w = self.cav_w + 1.6 * mm
        self.entry = Extrude(Sketch.polygon(points=ccw([(-w / 2, -0.2 * mm), (w / 2, -0.2 * mm),
                                                        (w / 2, DOOR_TOP + 0.2 * mm),
                                                        (-w / 2, DOOR_TOP + 0.2 * mm)])).on(self.end),
                             self.wall + 0.2 * mm, cut=True)
        self.seat = Datum.offset(self.origin, self.seat_z)
        # four ribs on the ledge against the long walls, 0.2mm off the board's edges, sloped on top at 45deg
        for i, (x0, side) in enumerate([(-2 * mm, 1), (-2 * mm, -1), (22 * mm, 1), (22 * mm, -1)]):
            frame = Datum.frame(at=(x0, 0 * mm, 0 * mm), normal="+x")
            self.add(f"rib_frame_{i}", frame)
            profile = [(y0 - 1 * mm, self.seat_z - 0.1 * mm), (y0, self.seat_z - 0.1 * mm), (y0, self.seat_z + self.rib_h),
                       (y0 - 1 * mm, self.seat_z + self.rib_h - 1 * mm)]
            self.add(f"rib_{i}", Extrude(Sketch.polygon(points=ccw([(side * y, z) for y, z in profile])).on(frame),
                                         4 * mm))
        self.bosses = Cylinder(3 * mm, H - self.seat_z).on(self.seat).at_each(
            [(-self.cav_l / 2 + 2.2 * mm, self.cav_w / 2 - 2.2 * mm),
             (-self.cav_l / 2 + 2.2 * mm, -self.cav_w / 2 + 2.2 * mm)])
        self.pilots = Holes(hole.pilot(M2, kind="forming"), depth=5.5 * mm).through(self.bosses.top)
        self.allow("potential-overhang", on=self.pilots, reason="a blind 1.6mm pilot's roof: a 1.6mm bridge")
        # the socket's recess: the wall thinned from inside to a 1.2mm web
        self.usb_in = Datum.frame(at=(self.cav_l / 2, 0 * mm, st.socket), normal="-x")
        self.recess = Extrude(Sketch.rect(9.6 * mm, 3.5 * mm).on(self.usb_in), self.wall - 1.2 * mm, cut=True)
        self.allow("potential-overhang", on=self.recess, reason="a 9.6mm flat floor, 0.8mm deep: a short bridge")
        # the switch's slot in the +y wall
        self.sw_out = Datum.frame(at=(BOARD_X + SW_X, D / 2, 0 * mm), normal="+y")
        self.sw_slot = Extrude(Sketch.rect(8 * mm, 2.75 * mm).on(self.sw_out, offset=(0 * mm, st.board_top + 1.75 * mm)),
                               self.wall + 0.5 * mm, cut=True)
        self.allow("potential-overhang", on=self.sw_slot, reason="an 8mm flat floor in a 2mm wall: a short bridge")
        for name in ("front", "back", "left", "right"):  # the rim's outer edges, on the bed
            self.add(f"bed_{name}", Chamfer(0.4 * mm, edges_between=(self.body.top, getattr(self.body, name))))
        self.port("board_seat", self.seat)
        self.port("outside", self.body.right)
        self.port("inner_xp", self.upper.side["+u"])  # the +x wall's inner face above the ledge
        self.port("rib_face", self.rib_0.face("-y"))  # a rib's face the board's +y edge sits 0.2mm from
        self.port("ledge_under", self.pocket.end)  # the ledge's underside, 0.2mm over the holder

    def checks(self):
        yield min_wall()


class Door(Part):
    def build(self):
        self.level = Datum.offset(self.origin, RAIL)
        self.plate = Box(60.3 * mm, 33.7 * mm, DOOR_T).on(self.level, offset=(-1.05 * mm, 0 * mm))
        self.pull = Extrude(Sketch.slot(8 * mm, 3 * mm).on(self.plate.top, offset=(-23 * mm, 0 * mm)), DOOR_T,
                            cut=True)
        self.edge = Chamfer(0.79 * mm, edges_of=self.plate.bottom)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.plate.top)
        self.seat = Datum.offset(self.origin, DOOR_TOP)
        self.port("top_seat", self.seat)

    def checks(self):
        yield min_wall()


class Lid(Part):
    wall: Length = 2 * mm
    cav_l: Length = 58.4 * mm
    cav_w: Length = 32.4 * mm
    thickness: Length = 1.6 * mm
    gap: Length = 0.2 * mm
    lip_h: Length = 2 * mm
    lip_t: Length = 1.2 * mm
    standoff: Length = 1.8 * mm

    def build(self):
        st = Stack(self.standoff)
        RIM_Z, BOARD_TOP, SEAT_Z = st.rim, st.board_top, st.seat
        L, D = self.cav_l + 2 * self.wall, self.cav_w + 2 * self.wall
        self.level = Datum.offset(self.origin, RIM_Z)
        self.plate = Box(L, D, self.thickness).on(self.level)
        w, d = self.cav_l - 2 * self.gap, self.cav_w - 2 * self.gap
        self.lip = Box(w, d, self.lip_h).on(self.plate.bottom)
        self.lip_pocket = Extrude(Sketch.rect(w - 2 * self.lip_t, d - 2 * self.lip_t).on(self.lip.top), self.lip_h,
                                  cut=True)
        boss_at = [(-self.cav_l / 2 + 2.2 * mm, self.cav_w / 2 - 2.2 * mm),
                   (-self.cav_l / 2 + 2.2 * mm, -self.cav_w / 2 + 2.2 * mm)]
        # notches in the lip: round the bosses, and the switch (frame at the lip's free end: n -z, u -x, v +y)
        self.lip_end = Datum.frame(at=(0 * mm, 0 * mm, RIM_Z - self.lip_h), normal="-z")
        self.notches = Extrude(Sketch.circle(3.2 * mm).on(self.lip_end).at_each([(-x, y) for x, y in boss_at]),
                               self.lip_h, cut=True)
        self.sw_notch = Extrude(Sketch.rect(9.5 * mm, 2.4 * mm).on(self.lip_end, offset=(-(BOARD_X + SW_X), 15.4 * mm)),
                                self.lip_h, cut=True)
        self.usb_notch = Extrude(Sketch.rect(2 * mm, 10.4 * mm).on(self.lip_end, offset=(-28.4 * mm, 0 * mm)),
                                 self.lip_h, cut=True)
        self.window = Extrude(Sketch.rect(22.8 * mm, 12.8 * mm).on(self.plate.top, offset=(BOARD_X + 0.5 * mm,
                                                                                            0 * mm)),
                              self.thickness, cut=True)
        for i, y in enumerate((-9 * mm, -1 * mm)):
            self.add(f"button_{i}", Extrude(Sketch.circle(2.5 * mm).on(self.plate.top, offset=(BOARD_X + SW_X, y)),
                                            self.thickness, cut=True))
        self.screws = Holes(hole.clearance(M2), at=boss_at).through(self.plate.top)
        # hold-down feet on the board's corners (clear of the buttons and the switch) and a stop at its -x edge;
        # on the plate's underside: n -z, u -x, v +y
        foot_h = RIM_Z - (BOARD_TOP + 0.1 * mm)
        self.under = Datum.frame(at=(0 * mm, 0 * mm, RIM_Z), normal="-z")  # the notches split plate.bottom
        self.feet = Box(2.4 * mm, 2.4 * mm, foot_h).on(self.under).at_each(
            [(-25.8 * mm, 13 * mm), (-25.8 * mm, -13 * mm), (14.5 * mm, -13.8 * mm)])
        self.stop = Box(1.2 * mm, 6 * mm, RIM_Z - (SEAT_Z + 0.4 * mm)).on(self.under, offset=(17.1 * mm, 0 * mm))
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.plate.top)
        self.port("underside", self.lip_pocket.end)

    def checks(self):
        yield min_wall()


class Gadget(Assembly):
    standoff: Length = 1.8 * mm  # the board's underside above the holder's top

    def build(self):
        self.base = Base(standoff=self.standoff)
        self.door = Door()
        self.lid = Lid(standoff=self.standoff)
        self.holder = Holder()
        self.pcb = Pcb()
        joint(self.door.top_seat, self.holder.foot)
        joint(self.base.board_seat, self.pcb.underside, offset=(BOARD_X, 0 * mm, 0 * mm))
        self.plug = Plug(connector=USB_C, clearance=0.3 * mm)
        joint(self.pcb.usb, self.plug.tip)
        self.usb = Cut(self.base, by=self.plug)

    def checks(self):
        yield no_interference(self.pcb, self.base)
        yield no_interference(self.pcb, self.lid)
        yield no_interference(self.holder, self.base)
        yield no_interference(self.holder, self.door)
        yield no_interference(self.door, self.base)
        yield no_interference(self.lid, self.base)
        yield no_interference(self.lid, self.plug)
        yield screw_fits(M2, 6 * mm, through=self.lid.screws, into=self.base.pilots)
        yield gap(self.pcb.edge_xp, self.base.inner_xp, at_least=0.5 * mm, at_most=0.5 * mm,
                  name="the board's USB end 0.5mm from the end wall (housing-electronics: 0.5mm)")
        yield gap(self.pcb.edge_yp, self.base.rib_face, at_least=0.15 * mm, at_most=0.25 * mm,
                  name="the board 0.2mm off the locating ribs: it drops in and cannot wander (OLED window 0.4mm)")
        yield gap(self.holder.roof, self.base.ledge_under, at_least=0.15 * mm, at_most=0.25 * mm,
                  name="the holder's top 0.2mm under the ledge: it drops in from below and the door holds it up")
        yield gap(self.pcb.oled_top, self.lid.underside, at_least=0.4 * mm, at_most=0.8 * mm,
                  name="the OLED module 0.4mm or more under the lid (its tolerance), not so far the window is deep")
        yield check("the button caps poke into the lid's holes (tip above the lid's underside, under its top)",
                    Stack(self.standoff).rim < Stack(self.standoff).board_top + 5 * mm
                    < Stack(self.standoff).rim + self.lid.thickness)
        yield gap(self.pcb.socket_face, self.base.outside, at_most=1.2 * mm,
                  name="the socket's mouth within 1.2mm (a min_wall web) of the outside")


__main_part__ = Gadget
