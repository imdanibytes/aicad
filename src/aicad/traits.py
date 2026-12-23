"""Part traits (part traits spec; open core spec §4.6): what a part is to the engineering checks, declared by the part's
class (`Part.traits`, a frozenset of trait names, inherited) and read with `has(part, ...)` or, where a check needs a
role a kit gives, `capable(part, ...)`, never by asking which catalogue class it is. The catalogue's parts declare
theirs; a part of your own takes a trait by declaring it and providing what the trait lists, and gets the same
treatment.

A registry kits add to. The core's traits (`CORE`) are the ones its own checks read by name: the flexible bodies
(`belt`, `cable`, `sheath`, the `member` between two ports), what a cable is clipped to or carried in (`clip`,
`cable-carrier`, the drag chain's until it moves with its part), what a cable or a wire reads of the part it leaves
(`lead`, `dc-motor`, `motor`), `seal`, `spring`, `retaining-ring`, `foot` and `section`, and the two ends of a thread relation the
build finds (`threaded`, `nut`). A kit declares its own as `Kit(traits=...)`
(the section's handler is `aicad.kit.trait_section`: one owner per trait name, a clash refused naming both), the machine roles
among them (the mech kit's guides, screws, gears and drives, the cnc kit's T-slot frame and its head). A check of the
core that needs a kit's role asks by capability (`CAPABILITIES`: "any trait declaring `rail-track`"), so a trait a
kit adds with a capability is read as the catalogue's part of that role is.

`aicad help traits` prints `aicad.help.trait_kinds.traits_text()`. Pure Python: never imports OCP or the kernel."""
from dataclasses import dataclass, field

from aicad import kit as registry


@dataclass(frozen=True)
class Trait:
    """One trait: its `name` (lower case, words joined by `-`), what the checks do with a part that has it (`means`),
    what the part must provide as the checks read it (`provides`, "" for nothing) and the roles the core's checks read
    it by (`capabilities`, names of `CAPABILITIES`). The catalogue classes that declare it say so themselves
    (`Part.traits`); `aicad help traits` lists them (`aicad.help.trait_kinds.declared_by`)."""

    name: str
    means: str
    provides: str = ""
    capabilities: frozenset = field(default_factory=frozenset)


# a capability: what a core check does with a part whose trait declares it (the role it asks for, never a trait's name)
CAPABILITIES = {
    "rail-track": "a profile rail: the stiffness loop's rail, a guide pair's track along its own +x with a "
                  "rail-runner (part states; the build order draws it into its runner), cut to length in the fab "
                  "pack; never a cnc-stock part's guide face",
    "rail-runner": "rides a rail-track: the stiffness loop's guide spring with its preload's band (it provides "
                   "spec and preload), a guide pair's runner (part states, the build order's note)",
    "screw-track": "a screw a screw-runner runs on: a guide pair along its own +z (part states; the build order "
                   "screws it into its runner), cut to length with its machined ends in the fab pack",
    "screw-runner": "runs on a screw-track: a guide pair's runner (part states, the build order's note)",
    "thrust-support": "a screw's end support: a fixed one (spec.style \"fixed\") holds its screw's thrust (holds, "
                      "the stiffness loop) and sets the screw's machined ends (the fab pack)",
    "drive-train": "a drive train's part: on the stiffness loop as the drive",
    "guide-rod": "a round guide: a rod-runner touching it slides along it (holds' sliding joint, the stiffness "
                 "loop), the same all along a slide's line (part states)",
    "rod-runner": "slides on a guide-rod: a sliding joint (holds), its rod's load in its path (loads); on its rod, "
                  "the same all along a slide's line (part states)",
    "t-slot": "a T-slot a slot-clamp clamps in (holds' connections, a T-nut's turn along it), its slot width under a "
              "clip (spec.slot, spec.w, spec.h), cut to length",
    "slot-clamp": "clamps in a t-slot: a joint, never a contact (holds, the stiffness loop); a single-hole joint's "
                  "turn hint",
    "slot-bracket": "T-slot hardware joining two members, never a load-path member (holds, the stiffness loop); a "
                    "T-nut on it turns along it",
    "hanging-flange": "a flange (its flange port) a load hanging from is a load-path note (lint)",
    "rigid-block": "a rigid block on the stiffness loop (the stiffness loop)",
    "mesh-axis": "turns about its own +z in mesh with another of its kind (axes parallel, at their centre distance: "
                 "spec.pitch_d): slides along its axis out of mesh, turning if helical, a herringbone never (part "
                 "states, the build order)",
    "meshes": "meshes with another meshing part: their overlap at the mesh is by design (parts-overlap leaves it out)",
    "goes-with-shaft": "jointed into its shaft's keyseat, it comes off with the shaft through the hub it also touches "
                       "(the build order)",
    "sprung-ring": "a retaining ring: it goes along its shaft or bore to its groove held open (or closed) by circlip "
                   "pliers, as its sprung_tube() (the build order)",
    "stock-bore": "its bore is its stock's, never a pocket (drawings; it provides bore)",
    "tube-member": "a tube placed along its legs (_weld_legs) with its wall (wall, wall_stations): a sling's rail and "
                   "a pin's plates skip it (mech.stands)",
}

# the core's traits: the ones its own checks read by name (the module docstring says why each is the core's)
CORE = {t.name: t for t in (
    Trait("motor", "a motor whose case runs warm: its case temperature beside it (holds: a part it touches is read at "
          "a warm motor's case, 50°C, unless it declares its own service_temp); its holding stiffness where it holds "
          "(the stiffness checks), its torque against a cable's drag", "spec.torque, holding"),
    Trait("lead", "its `lead` port is its own cable's exit: the cable starts there with no allowance, and a span that "
          "can't turn moves its other end (cables_ok)", "a lead port"),
    Trait("dc-motor", "its power lead turns a DC motor: a + and - reversed on it turns it backwards (wiring_ok's "
          "polarity)", "a lead port with power"),
    Trait("section", "a member read by its catalogue section, never sliced (the stiffness loop)", "spec (a section)"),
    Trait("foot", "what the machine stands on: feet_ok, holds' supports, reach's desk", "spec"),
    Trait("seal", "an O-ring, a washer or a diaphragm squeezed between two parts: its overlap with them is by design "
          "(parts-overlap leaves it out); it closes the gap it sits in (fluid.passages_ok); never a wetted wall "
          "(fluid.walls_ok), never a clamp on another seal (fluid.seated_ok)", "gland (a fluid.Gland)"),
    Trait("spring", "a coil spring drawn at one length: its coils are bought, never a load-path member", "spec (a "
          "mech.CompressionSpring)"),
    Trait("cable-carrier", "carries cables (a drag chain): never a structural member; sheath, span and chain rules",
          "its chain spec"),
    Trait("retaining-ring", "a circlip in its groove: the build order takes it along its shaft or bore past the end, "
          "held sprung", "sprung_tube(): (inner radius, outer radius, length) mm along its own +z, as pliers hold it "
          "to pass", frozenset({"sprung-ring"})),
    Trait("belt", "a timing belt round its pulleys: a flexible body solved after its owner, never a load-path member "
          "or a rigid block (holds, the stiffness loop, part states); its tension in sizing; cut to length",
          "spec (a belt spec)"),
    Trait("cable", "a cable along its route: solved after the rest, carrying no load and joining nothing; its spans, "
          "clips and bend rules (cables_ok)", "spec, route"),
    Trait("sheath", "a sleeve over cables between clips: solved after the rest like a cable; the sheath rules",
          "spec"),
    Trait("member", "a member between two ports of parts that move apart (a spring hooked between two arms): drawn "
          "by the kernel between its ports as placed and re-solved at every pose a sweep moves either end to, never "
          "moved rigidly (turns_ok); its force and limits at every pose (springs_ok)", "ends (two frame ports), "
          "solve(a, b) (aicad.mechanism.member)"),
    Trait("clip", "holds cables to a host: drawn on its host, never a structural member; the clip rules", "spec"),
    Trait("threaded", "an external thread along its own +z (a screw, a bolt, a stud): coaxial in a tapped hole or a "
          "nut of its own thread, a found thread relation (aicad.kernel.related)", "thread_spec(), thread_span(), "
          "modelled"),
    Trait("nut", "an internal thread along its own +z from z = 0 (a nut): a threaded part coaxial in it is a found "
          "thread relation (aicad.kernel.related)", "thread_spec(), thread_span(), thread_end()"),
)}

TRAITS: dict = dict(CORE)  # name -> Trait: the core's, then each registered kit's (`aicad.kit.trait_section`), in load order


def load() -> None:
    """The built-in kits loaded (their traits registered), unless they are loading now."""
    if not registry.loading():
        registry.load_builtin()


def _known(name: str) -> bool:
    """Whether `name` is a registered trait, the built-in kits loaded first where it is not (yet) found."""
    if name not in TRAITS:
        load()
    return name in TRAITS


def has(part, *names: str) -> bool:
    """Whether `part` (a part, or None) has any of the traits `names` (each a registered trait's)."""
    for n in names:
        if not _known(n):
            raise KeyError(f"unknown trait {n!r}")  # builtin-ok: a kernel bug, never the user's
    own = getattr(part, "traits", None)
    return bool(own) and any(n in own for n in names)


def capabilities_of(part) -> frozenset:
    """The capabilities `part`'s traits declare (a trait it declares that no kit registers declares none)."""
    own = getattr(part, "traits", None)
    return _capabilities(frozenset(own)) if own else frozenset()


@registry.per_registry
def _capabilities(names) -> frozenset:
    return frozenset(c for n in names if n in TRAITS for c in TRAITS[n].capabilities)


def capable(part, *capabilities: str) -> bool:
    """Whether any trait of `part` (a part, or None) declares any of `capabilities` (each one of `CAPABILITIES`): how a
    core check asks for a role a kit's trait gives ("any trait declaring `rail-track`")."""
    for c in capabilities:
        if c not in CAPABILITIES:
            raise KeyError(f"unknown capability {c!r}")  # builtin-ok: a kernel bug, never the user's
    return bool(capabilities_of(part) & set(capabilities))


def owner(name: str) -> str:
    """The kit that declares the trait `name` ("core" for the core's)."""
    if name in CORE:
        return "core"
    _known(name)
    return next((k.name for k in registry.KITS.values() if any(t.name == name for t in k.traits)), "core")
