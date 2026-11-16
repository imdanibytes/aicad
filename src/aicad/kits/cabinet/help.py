"""`aicad help cabinet`: the cabinet kit's page (`aicad.kits.cabinet`), its figures read from the kit's own rows.

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.kits.cabinet.rows import (
    BRUSH_100,
    DOOR_GASKET,
    FAN_120,
    GLAND_M16,
    GRILLE_120,
    SLEEVE_PET_10,
    WINDOW_GASKET,
)


def _gasket(g) -> str:
    lo, hi = g.compression
    return f"{g.name}: {g.free:g}mm free, works {lo:.0%} to {hi:.0%} ({g.source.kind})"


def cabinet_text() -> str:
    """`aicad help cabinet`: sheet-metal cabinets with a door, window, entries and vents, and their checks."""
    lo, hi = GLAND_M16.clamp
    lines = [
        "aicad help cabinet: enclosures of any size, from bent sheet (aicad.kits.cabinet)",
        "",
        "    from aicad.kits import cabinet",
        "    SPEC = cabinet.shell((400*mm, 300*mm, 350*mm),",
        "        door=cabinet.door(hinge=\"left\", window=cabinet.window((200*mm, 150*mm))),",
        "        openings=[cabinet.entry(\"bottom\", (-100*mm, 60*mm), cabinet.GLAND_M16, name=\"feed\"),",
        "                  cabinet.vent(\"right\", (40*mm, -60*mm), cabinet.FAN_120, name=\"fan\"),",
        "                  cabinet.vent(\"left\", (-40*mm, 60*mm), cabinet.GRILLE_120, name=\"outlet\")])",
        "    class Box(Assembly):",
        "        door_angle: Angle = 0 * deg",
        "        def build(self):",
        "            self.shell = cabinet.Cabinet(spec=SPEC, door_angle=self.door_angle)",
        "            self.cord = Cable(\"H05VV_F_3G1\", ends=(self.psu.inlet, self.plug.cord),",
        "                              via=[self.shell.feed_in, self.shell.feed_out])",
        "        def checks(self):",
        "            yield cabinet.sealed_ok(self.shell)    # every opening closed, each gasket in its range",
        "            yield cabinet.entries_ok(self.shell)   # every cable out through an entry that holds it",
        "            yield cabinet.vents_ok(self.shell)     # each fan an outlet of its free area; every vent filtered",
        "",
        "The shell (cabinet.shell(size, t=1.5mm, radius=2t, frame=(20, 20, 20, 20)mm, corners=\"welded\", door=,",
        "openings=, colour=)): its origin at the middle of the floor's underside, x across, y from the front (-y,",
        "the door) back, z up. Its body is one blank of steel (DC01, process sheet): the back, the four walls bent",
        "forward, their corners closed (Corner) and welded, each wall's front edge returned inward as a lip; frame=",
        "the lips' widths (left, right, bottom, top: a wide bottom lip is a fascia). Every outer bend has radius=",
        "inside (2t by default: one radius on every outer edge). Behind the lips, the door frame: a flanged ring",
        "welded to the walls, set back so the door's gasket bears on it.",
        "",
        "The door (cabinet.door(hinge=\"left\", reveal=3mm, gasket=DOOR_GASKET, gap=None, window=None, handle=True,",
        "colour=, handle_colour=)): flush in the lips' opening, reveal clear all round, on two hinges whose axis is",
        "in the middle of the reveal, in front of the face; its gasket on its inside face, the frame gap= behind it",
        "(default: the middle of the gasket's range). Cabinet(door_angle=) turns it: 0 shut, outward as it grows",
        "(-o shell.door_angle=95deg). The shell's own checks hold the door clear of the body and the frame at its",
        "pose; sealed_ok reads it shut whatever the pose.",
        "",
        "The window (cabinet.window((w, h), at=(u, v), t=6mm, colour=\"#6B7682\", gasket=WINDOW_GASKET)): an",
        "opening in the door, a polycarbonate pane behind it on its gasket (EN 12417 names polycarbonate for a",
        "machine's guard windows); its pane clear of the door frame's opening, else refused.",
        "",
        "Openings (any panel but the front; at=(u, v) from the panel's middle, u and v by the face-frame rule:",
        "seen from outside u right and v up on the walls; on the top u +x, v +y; on the bottom u -x, v +y):",
        f"- cabinet.entry(panel, at, GLAND_M16, name=): a gland for one cable Ø{lo:g} to {hi:g}mm ({GLAND_M16.source.kind}:",
        "  LAPP's); ports <name>_in and <name>_out on the shell (run the cable from inside out through both).",
        "  plugged=True: a blanking plug, no cable. sleeve=SLEEVE_PET_10, lanes=n: a bundle gathered in a braided",
        (f"  sleeve ({SLEEVE_PET_10.fits[0]:g} to {SLEEVE_PET_10.fits[1]:g}mm, {SLEEVE_PET_10.source.kind}), the gland "
         "clamping the sleeve (the bundle's strain"),
        "  relief and seal); ports <name>_in_<i>, <name>_out_<i>.",
        (f"- cabinet.entry(panel, at, BRUSH_100, name=, lanes=n): a brush plate, a {BRUSH_100.slot[0]:g} x "
         f"{BRUSH_100.slot[1]:g}mm slot for a bundle up"),
        f"  to Ø{BRUSH_100.bundle:g}mm (its cables' diameters at 70% fill); ports <name>_in_<i>, <name>_out_<i>.",
        (f"- cabinet.vent(panel, at, FAN_120, name=, blows=\"in\", filter=True): a filter fan ({FAN_120.flow:g}m³/h "
         f"free, {FAN_120.free_area / 100:g}cm²"),
        f"  free area); GRILLE_120 an outlet filter ({GRILLE_120.free_area / 100:g}cm²). Both {FAN_120.source.kind}.",
        "An opening off its panel's flat field (clear of its bends and the door frame's flanges) or over another is",
        "refused at its line (bad-cabinet).",
        "",
        "Earth (cabinet.shell(..., earth=(u, v))): an M5 stud welded on the floor inside at (u, v), another on the",
        "door's inside by the hinge, a 2.5mm² green-yellow strap across the hinge between them; the shell's port",
        "earth is the body stud's bond, for the enclosing assembly's protective conductor (electrics_ok's earthed",
        "walks it). The door frame is welded to the body; the hinges and vents are bonded through their fixings",
        "(not modelled).",
        "",
        "Gaskets (drawn as fitted, compressed to the gap the design leaves them; a GasketRow of your own works):",
        f"- DOOR_GASKET, {_gasket(DOOR_GASKET)}",
        f"- WINDOW_GASKET, {_gasket(WINDOW_GASKET)}",
        "",
        "The checks (each on a cabinet.Cabinet, a part of the checking assembly or below it):",
        "- cabinet.sealed_ok(shell): every opening closed: the door on its gasket and the window on its own, each",
        "  gasket's compression (1 - the gap the model leaves it / its free height, read along lines round it to the",
        "  face it bears on) within its row's range; each gland on a cable (or plugged); each vent filtered; each",
        "  housing's frame over its cut-out by its gasket's width and touching the panel; the door frame touching",
        "  the walls; the body's corners welded or sealed. A failure (cabinet-open) names the opening and how a chip",
        "  gets in.",
        "- cabinet.entries_ok(shell): each cable below the checking assembly whose solved path crosses the shell's",
        "  outside crosses it in an entry's bore or slot, and the entry holds it: a gland one cable within its",
        "  range (or a sleeved bundle: the bundle within its sleeve, the sleeve within the gland's range), a brush",
        "  plate a bundle within its slot. A failure (cabinet-entry) names the cable, where it crosses and what it",
        "  passes (the door's opening, a vent's cut-out, the bare panel). The shell's own door strap is not read.",
        "- cabinet.vents_ok(shell): the fans blowing in have outlets (vents blowing out) of at least their free",
        "  area together, the fans blowing out inlets; every vent has its filter (cabinet-vent). Airflow and the",
        "  air's temperature are not modelled here.",
        "",
        "Not modelled: a back or side door, a latch, the pane's clamp bars, the brush's bristles (a cable passes",
        "them), a door's hidden hinges (its hinges stand in front of the face).",
    ]
    return "\n".join(lines) + "\n"
