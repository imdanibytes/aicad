"""`aicad help toolpath`: the kit's page."""

TEXT = """toolpath: G-code for a part's route, checked before anyone runs it (from aicad.kits import toolpath)

The route (aicad help making) says the blank, the setups, the tools and what holds the part. This kit adds how fast and
how deep each tool cuts, and which machine it is for. FreeCAD's CAM works out the moves and writes the files; aicad then
reads each file as the machine's control would and cuts the blank with it, in simulation.

    MILL = toolpath.machine("linuxcnc", speeds=(100*rpm, 12000*rpm), travel=(500*mm, 400*mm, 300*mm))
    CUTS = (toolpath.cut(END, speed=10000*rpm, feed=1200*mm/minute, down=4*mm, over=2*mm, flutes=3),
            toolpath.cut(DRILL, speed=4000*rpm, feed=200*mm/minute),
            toolpath.cut(TAP, speed=400*rpm, feed=None, pitch=0.8*mm))

    def checks(self):
        made = ROUTE(self)                                    # one making.route(...), given to both
        yield from making.route_ok(self, made)
        yield from toolpath.gcode_ok(self, made, machine=MILL, cuts=CUTS)

    aicad build part.py --level heavy         runs the checks
    aicad export part.py --format gcode       writes gcode/<part>/<setup>.nc and SETUPS.md, only if they all pass

It needs FreeCAD 26.3 or later (freecadcmd on the PATH): conda create -n cam -c conda-forge freecad. Without it the
checks fail, program-missing; nothing is skipped.

Controls: "linuxcnc" (one file a setup, tool changes in it) and "grbl" (one file a tool; it can't tap).
Each file's zero is said at its head: the part's front left corner, or its middle with zero={"op20": "centre"}, and Z0
what it stands on.

FreeCAD writes a curve as thousands of tiny steps. aicad joins them into longer lines and arcs, within= / 5 off them at most,
before it checks anything: a file a quarter to two thirds as long, which a small control can keep up with.

What is checked, on the text of the files alone
  the G-code makes the part      points all over the part's faces: just outside each the metal is gone, just inside it is
                                 still there, by within= (0.05mm). How far each mill bends, where it is the last to cut a wall,
                                 comes off that: a lighter finishing pass (leave=, finish=) or a shorter tool bends less
  <setup>'s G-code runs clear    the control knows every word; no feed is 0, no cut has the spindle stopped, no corner may be
                                 rounded freely; no rapid move, shank or holder meets the part, the stock or a clamp; no
                                 cut is deeper than the flutes; the speeds and travel are the machine's
  <setup>'s cuts stay within     each mill's heaviest cut, by the metal in its way, against the force= its making.mill
  their tools' force             states, which is what route_ok held the clamps to. kc= for a metal aicad has no figure for

What it can cut, from any number of setups
- flat floors, upright walls, drilled and tapped holes. A plain round hole through the part is drilled however it was
  modelled, where a setup has a drill of its size; one with a flat floor is drilled only if Holes made it
- chamfers and countersinks, by a making.chamfer_mill with the chamfer's own slope
- fillets, domes and other slopes, by a ball mill (making.mill with corner= half its d=): the flat mills before it leave steps
  its down= high, and it runs over them along X and then along Y, over= apart (left out: as close as leaves 0.02mm ridges).
  A corner rounder than the ball fits; a sharper one stays full, and the check says so
A face that leans over, that a clamp or the part leaves no room beside, or that no tool of the setup is there for gets no
toolpath: the check fails and names it.

How far to trust it
- Nothing written by this kit has been cut on a real machine. Run each file in the air first.
- The simulated cutter is round, at its nominal size. Its bend is read at about 1,500 spots or more on the walls, under the
  most its teeth push, either way off its path unless the cut is too thin to pull it in. An earlier pass is held
  to the metal it leaves: it may not bend through that into the wall. Not read: the give of the part (route_ok's gives=
  reads it), the holder or the machine, and chatter, heat, wear and packed chips. Drills' and taps' forces aren't read,
  nor is a thread's own shape.
- After the first setup the stock is read on a lattice of a quarter of a millimetre or so, and a holder that would touch
  it by less than that isn't seen.
- A point nearer than twice within= to a face's own edge isn't read; a face with no other is said to be unread.
- Where the clamps really stand, the tool lengths, the zero and the machine's own offsets are whoever runs it's to set."""


def toolpath_text() -> str:
    return TEXT
