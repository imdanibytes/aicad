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

Pure Python: never imports OCP or `aicad.kernel`."""
from aicad.kits.mech.spec import GearError, GearSpec, check_of, inv, inv_inverse

__all__ = ["GearError", "GearSpec", "check_of", "inv", "inv_inverse"]
