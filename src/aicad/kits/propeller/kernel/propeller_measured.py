"""`propeller.flies_ok` and `propeller.blades_ok` measured: the propeller's shape and its material as the design has them."""
from dataclasses import replace

import numpy as np

from aicad.analysis.kernel.backbone_reader import material_at
from aicad.checks import FAIL, PASS, Input
from aicad.core.foretold import Foretold, granted
from aicad.core.graph import ModelError
from aicad.core.units import A, MPa, N, record_text
from aicad.kernel.measure.base import check_result
from aicad.kits.aero.kernel.wash_measured import in_the_wash
from aicad.kits.aero.wing_sections import LEAST_REYNOLDS
from aicad.kits.propeller.blade_air import FASTEST_TIP, ON_A_DRONE, POWER_RATIO, THRUST_RATIO
from aicad.kits.propeller.blade_bend import Matter, bent
from aicad.kits.propeller.flying import TurningBlade, flat_out, hovering
from aicad.materials import value
from aicad.profile import surroundings
from aicad.process import material_of, project_materials
from aicad.strength.data import metal_figures

NAMED = 3  # parts in a propeller's air, by name, the widest first
POISSON = 0.4  # a plastic's, where its material gives none


def _turning(decl, profile) -> tuple:
    """`(the blade, its strength MPa, the record's inputs)`."""
    part = decl.prop
    name, data = material_at(part, profile)
    project = project_materials(profile)
    if data is None and isinstance(name, str):
        data = metal_figures(name, name, project)
    if data is None:
        raise ModelError(f"{part.path}: its material {name} has no modulus or yield_strength (MPa), and a blade twists as it "
                         f"is loaded; give them in project.toml:\n[materials.{name}]\nmodulus = ...\nyield_strength = ...",
                         path=part.path, code="unknown-material", source=part._source)
    known = value(name, "poisson", project=project)
    density = material_of(part, profile).density.value * 1000
    matter = Matter(float(data.e.value) * 1e6, density, POISSON if known is None else float(known.number))
    around = surroundings()
    air = around.air_past(part.shape.diameter / 10000)
    lift, power = ("{:g} to {:g}".format(*r) for r in (THRUST_RATIO, POWER_RATIO))
    by = "propellers measured by NASA and the University of Illinois"
    inputs = (Input("motor", repr(decl.motor), "given", decl.motor.source),
              Input("air", f"{air.density:.3f}kg/m³", "derived", around.said() or "the standard atmosphere"),
              Input("thrust measured over reckoned", lift, "derived", by),
              Input("torque measured over reckoned", power, "derived", by),
              Input("least thrust on a drone over reckoned", f"{ON_A_DRONE:g}", "derived", "five drones measured by NASA"))
    return TurningBlade(part.shape, matter, air), float(data.strength.value), inputs


def _whole(r) -> str:
    return f"{r.likely:.0f} ({r.least:.0f} to {r.most:.0f})"


def _some(paths) -> str:
    return ", ".join(paths[:NAMED]) + (f" and {len(paths) - NAMED} more" if len(paths) > NAMED else "")


def _foretold(decl, what: str, how: str, unit: str, r, inputs, **needs) -> Foretold:
    return Foretold(f"{decl.label}: {what}", how, unit, "running", r.likely, r.least, r.most, **needs,
                    parts=(decl.prop.path,), assumes=granted(inputs))


def measure_flies(node, decl, call):
    prop, _, inputs = _turning(decl, call.profile)
    low, high = decl.volts
    needs = decl.reserve * decl.thrust
    tired = flat_out(prop, decl.motor, low)
    fresh = tired if high == low else flat_out(prop, decl.motor, high)
    inside, lifts, stood = prop, tired.thrust, ""
    if not decl.alone:
        there, names, driven = in_the_wash(node, decl.prop)
        inside = replace(prop, stands=there)
        lifts = flat_out(inside, decl.motor, low, alone=False).thrust
        taken = f"{100 * (1 - lifts.likely / tired.thrust.likely):.0f}% of its lift"
        stood = (f". What stands in its air takes {taken}: {_some(names)}" if names else
                 f". Nothing in {node.part.path} stands in its air: declare this check on the assembly that holds the arms and the body")
        if driven:
            stood += f". Not read, propellers in its air: {_some(driven)}"
    kept = lifts.least / tired.thrust.least  # of the thrust to be sure of
    foretells = []
    said = (f"flat out it lifts {lifts}N at {_whole(tired.rpm)}rpm on {low:g}V, and takes {fresh.amps}A at "
            f"{_whole(fresh.rpm)}rpm on {high:g}V{stood}")
    if lifts.most >= decl.thrust:
        stand = hovering(prop, decl.motor, low, decl.thrust, alone=True)
        hover = stand if decl.alone else hovering(inside, decl.motor, low, decl.thrust, alone=False)
        foretells = [_foretold(decl, f"power to give {record_text(decl.thrust * N)}", "watts drawn from the battery, the motor on "
                               f"a thrust stand at that thrust on {low:g}V", "W", stand.watts, inputs)]
        said = (f"{record_text(decl.thrust * N)} takes {_whole(hover.rpm)}rpm, {hover.watts}W and "
                f"{100 * hover.throttle.likely:.0f}% throttle; {said}")

    def result(status, more, measured, expected, code=None):
        return check_result(node, decl, status, said + more, measured, expected, code=code, inputs=inputs, foretells=foretells)
    if fresh.tip > FASTEST_TIP:
        return result(FAIL, f". Its tips reach {fresh.tip:.2f} of the speed of sound, over {FASTEST_TIP:g}, where these sums no "
                            f"longer hold: a smaller propeller, more pitch or a lower kv", round(fresh.tip, 3), FASTEST_TIP,
                      "propeller-tip-speed")
    blown, _ = tired.turning
    working = float(np.interp(0.75 * blown.radii[-1], blown.radii, blown.reynolds))
    if working < LEAST_REYNOLDS:
        return result(FAIL, f". Not shown: this air is too thin, or the blades too narrow, for these sums: a Reynolds number of "
                            f"{working:.0f} three quarters of the way out, under {LEAST_REYNOLDS}", round(working), LEAST_REYNOLDS,
                      "propeller-thin-air")
    if fresh.amps.most > decl.motor.most:
        return result(FAIL, f". The motor bears {decl.motor.most:g}A: less pitch, a smaller propeller, a lower kv or fewer volts",
                      round(fresh.amps.most, 2) * A, decl.motor.most * A, "propeller-current")
    held = round(lifts.least, 3) * N, round(needs, 3) * N
    if lifts.least < needs:
        return result(FAIL, f". It must be sure of {needs:.3g}N, {decl.reserve:g} times that: a larger propeller, more pitch, or a "
                            f"stronger motor", *held, "propeller-thrust")
    foretells += [_foretold(decl, "thrust flat out", f"the motor on a thrust stand, full throttle on {low:g}V", "N", tired.thrust,
                            inputs, at_least=needs / kept),
                  _foretold(decl, "current flat out", f"the motor on a thrust stand, full throttle on {high:g}V", "A",
                            fresh.amps, inputs, at_most=decl.motor.most)]
    return result(PASS, f"; tips at {fresh.tip:.2f} of the speed of sound", *held)


def measure_blades(node, decl, call):
    prop, strength, inputs = _turning(decl, call.profile)
    full = flat_out(prop, decl.motor, decl.volts[1])
    blown, rpm = full.turning
    got = bent(prop.beam, blown, rpm, prop.matter)
    stress, turn = got.stress / 1e6, rpm / 60
    said = (f"at {rpm:.0f}rpm the highest stress is {stress:.3g}MPa, {got.at * 1000:.0f}mm out ({got.pull / 1e6:.2g}MPa of it the "
            f"spin's pull); the tips move {got.moves * 1000:.2g}mm and turn {abs(full.twist):.2g}deg "
            f"{'finer' if full.twist < 0 else 'coarser'}; the blades ring at {', '.join(f'{m:.0f}' for m in got.modes)}Hz against "
            f"{turn:.0f} turns a second")
    limit = strength / decl.margin

    def result(status, more="", code=None):
        return check_result(node, decl, status, said + more, round(stress, 2) * MPa, round(limit, 2) * MPa, code=code, inputs=inputs)
    if stress > limit:
        return result(FAIL, f". Its material bears {strength:g}MPa, over a margin of {decl.margin:g}: thicker blades "
                            f"(propeller.shape(thick=)), a stronger material or a slower motor", "propeller-stress")
    return result(PASS)


__all__ = ["measure_blades", "measure_flies"]
