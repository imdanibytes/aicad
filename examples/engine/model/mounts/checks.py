"""The engine mounts' checks (grown bodies spec §7 proof 3): each bracket's two M10s through its foot into the block's
boss, and the brief's engine mass and centre of mass (`model/mounts/dims.py`, the loads' basis) held to the model's."""
import math

from aicad import M10, centre_of_mass, check, mass, mm, screw_fits
from model.mounts.dims import BOLT_LEN, ENGINE_COM, ENGINE_MASS

MASS_TOL = 0.02   # the brief's mass within 2% of the model's (the brackets and their bolts added since it: under 1kg)
COM_TOL = 5.0     # mm, its centre of mass


def mount_checks(engine):
    casting = engine.block.casting
    for bracket, taps in zip(engine.mounts, (casting.mount_taps_in, casting.mount_taps_ex)):
        yield screw_fits(M10, BOLT_LEN * mm, through=bracket.bolts, into=taps)
    got = mass(engine).value / 1000  # g to kg
    yield check("mounts: the brief's engine mass", abs(got - ENGINE_MASS) <= MASS_TOL * ENGINE_MASS,
                measured=f"{got:.2f}kg", expected=f"{ENGINE_MASS:g}kg within {MASS_TOL:.0%} (model/mounts/dims.py)")
    com = tuple(c.value for c in centre_of_mass(engine))
    off = math.dist(com, ENGINE_COM)
    yield check("mounts: the brief's centre of mass", off <= COM_TOL,
                measured=f"({com[0]:.1f}, {com[1]:.1f}, {com[2]:.1f})mm, {off:.1f}mm off",
                expected=f"{ENGINE_COM} within {COM_TOL:g}mm (model/mounts/dims.py)")
