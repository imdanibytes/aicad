"""The mechanism kit (G1 spec §2): involute spur gears, external and internal.

A gear starts as a value, `GearSpec` (§2.1): teeth, module, pressure angle,
profile shift (`"auto"` avoids undercut), backlash (the project's `[fits]
gear_backlash` unless given) and KHK's dimensions. Every geometry, placement
and check reads that one spec, so they cannot drift apart. A spec refused
at its line is `bad-gear`, naming the fix (`GearError`).

    from aicad.kits import mech

    sun = mech.GearSpec(12, 1.5 * mm)          # shift="auto": 0.30, no undercut
    sun.pitch_d, sun.tip_d, sun.top_land       # Quantities

    def checks(self):
        yield from sun.checks()                  # no undercut, top land, module on FDM

Tooth profiles (§2.2) are path sketches, each flank one involute spline:

    ring = mech.GearSpec(42, 1.5 * mm, internal=True)
    teeth = Extrude(mech.gear_sketch(sun), 8 * mm)                # tooth k at 360k/z deg, tooth 0 on +u
    hole = Extrude(mech.ring_sketch(ring).on(disc.end), cut=True) # the ring's toothed hole, space 0 on +u

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.kits.mech.spec import GearError, GearSpec, check_of, inv, inv_inverse
from aicad.kits.mech.tooth import gear_sketch, ring_sketch

__all__ = ["GearError", "GearSpec", "check_of", "gear_sketch", "inv", "inv_inverse", "ring_sketch"]
