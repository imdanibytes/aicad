"""Part traits (part traits spec): what a part is to the kernel's engineering checks, declared by the part's class
(`Part.traits`, a frozenset of the names below, inherited) and read with `has(part, ...)`, never by asking which
catalogue class it is. The catalogue's parts declare theirs; a part of your own takes a trait by declaring it and
providing what the trait lists, and gets the same treatment.

`aicad help traits` prints `traits_text()`. Pure Python: never imports OCP or the kernel."""
import textwrap
from dataclasses import dataclass


@dataclass(frozen=True)
class Trait:
    name: str
    means: str  # what the kernel does with a part that has it
    provides: str  # what the part must provide, as the kernel reads it ("" for nothing)
    catalogue: str  # the catalogue classes that declare it


TRAITS = {t.name: t for t in (
    Trait("rod", "a round guide: a bushing touching it slides along it (holds, tip_ok, part states); its riders' "
          "friction in drives; a member read by its section", "spec.d", "Rod"),
    Trait("bushing", "a linear bearing: slides on a rod (a sliding joint in holds and tip_ok; a rod's load in its "
          "path); its friction in drives", "spec.length, spec.bore", "LinearBearing"),
    Trait("rail", "a profile rail: a carriage on it is a guide spring (tip_ok); its riders' friction; a guide "
          "pair in part states; cut to length in the fab pack; not a cnc-stock part's guide face", "spec",
          "Rail"),
    Trait("carriage", "rides a rail: a guide spring with its preload's band (tip_ok); its friction in drives; a "
          "guide pair in part states", "spec, preload", "Carriage"),
    Trait("ball-screw", "a ball screw: with its ball nut a guide pair in part states; cut to length", "spec",
          "BallScrew"),
    Trait("ball-nut", "a ball screw's nut: with its screw a guide pair in part states", "spec", "BallNut"),
    Trait("screw-support", "a screw's end support: a fixed one holds the screw's thrust (holds, tip_ok)",
          "spec.style", "EndSupport"),
    Trait("drive", "a drive train's part: on the stiffness loop as the drive (tip_ok)", "", "BallScrew, BallNut, "
          "EndSupport, Coupler, Nema"),
    Trait("motor", "a motor whose case runs warm: its case temperature beside it (holds: a part it touches is read at "
          "a warm motor's case, 50°C, unless it declares its own service_temp); its holding stiffness where it holds "
          "(stiffness_ok, tip_ok), its torque against a cable's drag", "spec.torque, holding", "Nema"),
    Trait("lead", "its `lead` port is its own cable's exit: the cable starts there with no allowance, and a span that "
          "can't turn moves its other end (cables_ok)", "a lead port", "Nema, Servo, Spindle"),
    Trait("dc-motor", "its power lead turns a DC motor: a + and - reversed on it turns it backwards (wiring_ok's "
          "polarity)", "a lead port with power", "Spindle"),
    Trait("section", "a member read by its catalogue section, never sliced (tip_ok)", "spec (a section)",
          "Extrusion, Rod"),
    Trait("slotted", "a T-slot a slot nut clamps in (holds' connections); its slot width under a clip; cut to "
          "length", "spec.slot, spec.w, spec.h, length", "Extrusion"),
    Trait("slot-nut", "clamps in a slotted part's slot: a joint, never a contact (holds, tip_ok); a single-hole "
          "joint's turn hint", "", "TNut"),
    Trait("bracket", "joining hardware, never a load-path member (holds, tip_ok)", "", "Bracket"),
    Trait("flange-nut", "a flange nut: a load on its flange that hangs is a load-path note (lint)", "a flange port",
          "FlangeNut"),
    Trait("cutter", "the tool at a tip: the stiffness loop's tool (tip_ok), the controller's tool", "spec",
          "EndMill"),
    Trait("tool-holder", "holds the cutter: a rigid block on the loop (tip_ok), the controller's tool when no cutter "
          "is named", "", "Spindle"),
    Trait("foot", "what the machine stands on: feet_ok, holds' supports, reach's desk", "spec", "Foot"),
    Trait("gear", "a gear about its own +z: meshed with another (axes parallel, at their centre distance), it slides "
          "along its axis out of mesh, turning if helical, a herringbone never (part states, build order)",
          "spec (a mech.GearSpec)", "SpurGear, RingGear"),
    Trait("key", "a shaft key: jointed into its shaft's keyseat, it comes off with the shaft through the hub it "
          "also touches (build order)", "", "Key"),
    Trait("seal", "an O-ring, a washer or a diaphragm squeezed between two parts: its overlap with them is by design "
          "(parts-overlap leaves it out); it closes the gap it sits in (fluid.passages_ok); never a wetted wall "
          "(fluid.walls_ok), never a clamp on another seal (fluid.seated_ok)", "gland (a fluid.Gland)",
          "ORing, SealWasher, Diaphragm"),
    Trait("spring", "a coil spring drawn at one length: its coils are bought, never a load-path member", "spec (a "
          "mech.CompressionSpring)", "CoilSpring"),
    Trait("cable-carrier", "carries cables (a drag chain): never a structural member; sheath, span and chain rules",
          "its chain spec", "DragChain"),
    Trait("teeth", "meshes with another toothed part: their overlap at the mesh is by design (parts-overlap leaves it "
          "out)", "", "Worm, WormWheel, RackPiece"),
    Trait("tube", "a welded tube cut from stock: its bore is its stock's, never a pocket (drawings); its copes and "
          "templates (the weld fab pack)", "bore, centreline, wall_stations (with butt)", "Tube"),
    Trait("belt", "a timing belt round its pulleys: a flexible body solved after its owner, never a load-path member "
          "or a rigid block (holds, tip_ok, part states); its tension in sizing; cut to length", "spec (a belt spec)",
          "Belt"),
    Trait("cable", "a cable along its route: solved after the rest, carrying no load and joining nothing; its spans, "
          "clips and bend rules (cables_ok)", "spec, route", "Cable"),
    Trait("sheath", "a sleeve over cables between clips: solved after the rest like a cable; the sheath rules",
          "spec", "Sheath"),
    Trait("member", "a member between two ports of parts that move apart (a spring hooked between two arms): drawn "
          "by the kernel between its ports as placed and re-solved at every pose a sweep moves either end to, never "
          "moved rigidly (turns_ok); its force and limits at every pose (springs_ok)", "ends (two frame ports), "
          "solve(a, b) (aicad.mechanism.member)", "SpringBetween"),
    Trait("clip", "holds cables to a host: drawn on its host, never a structural member; the clip rules", "spec",
          "Clip"),
)}


def has(part, *names: str) -> bool:
    """Whether `part` (a part, or None) has any of the traits `names` (each one of `TRAITS`)."""
    for n in names:
        if n not in TRAITS:
            raise KeyError(f"unknown trait {n!r}")  # builtin-ok: a kernel bug, never the user's
    own = getattr(part, "traits", None)
    return bool(own) and any(n in own for n in names)


def traits_text() -> str:
    """`aicad help traits`."""
    lines = ["aicad part traits: what a part is to the engineering checks. A class declares its own, e.g.",
             '  traits = frozenset({"carriage"})', "and provides what the trait lists; the catalogue's parts declare "
             "theirs.", ""]
    for t in TRAITS.values():
        lines.append(t.name)
        for text in (t.means, *((f"provides: {t.provides}",) if t.provides else ()), f"catalogue: {t.catalogue}"):
            lines += textwrap.wrap(text, 116, initial_indent="    ", subsequent_indent="      ")
    return "\n".join(lines)
