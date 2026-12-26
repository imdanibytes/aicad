"""A change gear for a small lathe, module 3 with 20 teeth, milled from 10mm aluminium plate on a three-axis machine: aicad's
example of G-code for a part.

Intake:
- Purpose: one gear of a set that sets a lathe's feed, turned slowly and changed by hand (assumed).
- Size: module 3, 20 teeth, 10mm wide, a 12mm bore (assumed). 66mm across.
- Process: one or two are wanted, on a mill the shop has. No gear cutting machine (assumed).

Options considered, for the way its teeth are cut:
1. Hobbing. A hob cuts every tooth of any gear of its module in one pass across, truer and in minutes. It is what
   `process="gear"` checks, and the way to make more than a few; it needs a hobbing machine.
2. Wire erosion. It cuts a finer or a hardened gear as well as this one, slowly, on a machine few shops have.
3. Milling round the teeth with an end mill, straight down past them. Chosen, for one or two. It takes about three and
   a half hours of cutting, because the last cutter has to fit the rounding at a tooth's root: 1.14mm here, so a 2mm cutter
   10mm deep. Under about module 2 that cutter is too thin for its depth, and the teeth should be hobbed or eroded.

How it is made (`ROUTE`), from a 72 x 72mm piece of 10mm plate:
- op10 holds it by two corners that are cut away later, and drills the bore.
- op20 holds it by a screw through that bore on a 40mm spacer, so that nothing stands beside the teeth. A 10mm cutter takes the
  outside off, a 4mm one opens the gaps, and a 2mm one finishes them.

What is checked: that the route's tools reach (`making.route_ok`), then the G-code itself (`toolpath.gcode_ok`). FreeCAD writes it;
aicad reads the file back line by line, cuts the plate with it in simulation, and compares what is left with the gear, to
0.05mm: near enough for a lathe's change gear, not for a fast or a quiet one. How far the thin cutter bends counts in that;
how far the gear itself gives doesn't. Nothing has been cut on a real machine.

It needs FreeCAD (`aicad help toolpath`), and takes about three minutes:

    uv run aicad build examples/change_gear/parts/change_gear.py --level heavy
    uv run aicad export examples/change_gear/parts/change_gear.py --format gcode
"""
from aicad import Extrude, Holes, N, Part, kN, minute, mm, rpm
from aicad.kits import making, mech, toolpath

GEAR = mech.GearSpec(20, 3 * mm)
WIDTH, BORE = 10 * mm, 12 * mm

COLLET = ((40 * mm, 60 * mm),)  # an ER32 nut and what is over it
SLIM = ((14 * mm, 60 * mm),)  # a slim ER11 extension
DRILL = making.twist_drill("12mm drill", d=BORE, flute=60 * mm, out=80 * mm, holder=((20 * mm, 60 * mm),), force=900 * N)
ROUGH = making.mill("10mm end mill", d=10 * mm, flute=22 * mm, out=30 * mm, holder=COLLET, force=500 * N)
OPEN = making.mill("4mm end mill", d=4 * mm, flute=12 * mm, out=18 * mm, holder=SLIM, force=120 * N)
FINISH = making.mill("2mm end mill", d=2 * mm, flute=11 * mm, out=12 * mm, holder=((6 * mm, 20 * mm), *SLIM), force=30 * N)

# speeds and feeds for aluminium with carbide cutters: middling ones (assumed; take the cutter's maker's)
CUTS = (
    toolpath.cut(DRILL, speed=2500 * rpm, feed=300 * mm / minute),
    toolpath.cut(ROUGH, speed=9000 * rpm, feed=1200 * mm / minute, down=5 * mm, over=2.5 * mm, flutes=3),
    toolpath.cut(OPEN, speed=18000 * rpm, feed=1000 * mm / minute, down=1.2 * mm, over=0.8 * mm, finish=1.2 * mm,
                 flutes=3),
    toolpath.cut(FINISH, speed=20000 * rpm, feed=500 * mm / minute, down=0.7 * mm, over=0.3 * mm, leave=0.05 * mm,
                 finish=1 * mm, flutes=3),
)
MILL = toolpath.machine("linuxcnc", speeds=(100 * rpm, 24000 * rpm), travel=(500 * mm, 400 * mm, 300 * mm))


class ChangeGear(Part):
    """The gear: its teeth, and a bore the drill makes."""

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(GEAR), WIDTH)
        self.bore = Holes(BORE).through(self.teeth.end)

    def checks(self):
        made = ROUTE(self)
        yield from making.route_ok(self, made)
        yield from toolpath.gcode_ok(self, made, machine=MILL, cuts=CUTS,
                                    zero={"op10": "centre", "op20": "centre"})  # op20's is found by the bore


def ROUTE(gear):
    """How `gear` is made: the plate, then the two setups in order."""
    low, corner, top = gear.teeth.start, 30 * mm, WIDTH
    return making.route(
        making.block(3 * mm, above=0 * mm, below=0 * mm),
        making.setup("op10", up="+z", tools=DRILL, hold=making.straps(
            (corner, corner, top), (-corner, -corner, top), rest=low, away=("+x", "-x"), raised=10 * mm, force=8 * kN,
            friction=0.2)),
        making.setup("op20", up="+z", tools=(ROUGH, OPEN, FINISH), hold=making.bolted(
            (0 * mm, 0 * mm, top), rest=low, washer=30 * mm, seat=40 * mm, raised=10 * mm, force=15 * kN, friction=0.2)),
        fine=0.25 * mm)


__main_part__ = ChangeGear
