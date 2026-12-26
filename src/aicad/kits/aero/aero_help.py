"""`aicad help aero`: the aero kit's page (`aicad.kits.aero`). Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad help aero: what the air does to wings, fins and round bodies, with no mesh (from aicad.kits import aero)",
    "",
    "    class Tube(Part):",
    "        def in_air(self):                                            # what of this part is in the air, in its own axes",
    "            return [aero.RoundBody([(0, 20), (510, 20), (600, 0)])]  # (how far along z, radius) in mm: a tube and its nose",
    "    class Rocket(Assembly):                                          # its fins: wing.Wing (aicad help wing)",
    "        def checks(self):",
    "            yield aero.flies_straight(nose=(0, 0, 1), speed=20_000 * mm / s, margin=40 * mm)",
    "",
    "aero.flies_straight(nose=, speed=, margin=, angle=4): this assembly, knocked angle degrees off its way, is",
    "turned back by the air: the air's push acts at least margin behind its centre of mass, at the worst end of its range, with the",
    "wind from four sides in turn. nose= is the way it flies, in the assembly's axes. A rocket is given one to two of its own widths.",
    "The air is Earth's at sea level unless a sim, an override or project.toml says otherwise: aicad help surroundings.",
    "Codes: aero-turns-away, aero-too-fast (past 0.3 of the speed of sound), aero-thin-air, aero-turned (a wing stands sideways or backwards to",
    "the wind), aero-nothing (no part says what of it is in the air).",
    "",
    "A part says what of it is in the air by a method in_air() that gives a list, in mm and in its own axes:",
    "aero.RoundBody(stations, start=(0, 0, 0), along=(0, 0, 1)): a round body, ((how far along its axis, radius), ...), one end to the other.",
    "aero.Vane(leads, trails, thicks, cambers=()): a thin wing, its leading and trailing edge ((x, y, z), ...) at two places along it",
    "or more, and how thick it is there and how far its middle rises, shares of its width. Where it stands on a RoundBody, start it at",
    "the surface: what lies inside is left out.",
    "aero.Wash(radius, at=(0, 0, 0), along=(0, 0, -1)): the air a turning part drives: its blades' radius, the middle of their disc and the way",
    "the air goes. A propeller.Propeller has one; everything under it is pushed, and propeller.flies_ok takes that off the lift.",
    "The check reads them off the finished design, each where its part stands, all in each other's air. It names the parts that say",
    "nothing, and refuses a shape that reaches past its part's own body. A kit's own part needs only an in_air() to be read.",
    "",
    "How far to trust it. The sums (a vortex lattice, slender-body theory, wing sections by XFOIL) are fitted to nothing. Nine wings on",
    "bodies measured by NACA gave 0.93 to 1.15 of the push measured. A NASA rocket with three sets of fins gave 1.10 to 1.17, acting",
    "about half its width too far back: the likely figure is hopeful there, and why is not known. So the check takes a wing's push as",
    "anywhere from 0.8 to 1.1 of what it reckons, a range set from those measurements.",
    "",
    "The push on what stands in a propeller's air: 0.08 of the thrust on a wing under a V-22's rotor, where NASA measured 0.091 to 0.103.",
    "",
    "Not read: a blunt body's drag, a stall, wings past 10 degrees, gusts, a rocket's exhaust, one propeller's air on another.",
    "For air that breaks away solve the flow itself: aicad help flow. What turns: aicad help propeller.",
)


def aero_text() -> str:
    return "\n".join(_LINES)
