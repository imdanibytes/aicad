"""What a `drives` check puts on the frame its drive stands on, for `holds_ok` (`aicad.structure.loading`)."""
import numpy as np

from aicad.core.units import newtons_record as _n
from aicad.kernel.mass import mass_and_centre
from aicad.kernel.units import unit_of
from aicad.kits.mech.kernel.sizing_measured import _axis
from aicad.structure.loading import Acting, PointLoad


def push(node, decl, reader) -> Acting | None:
    """The load a `drives` check puts on the frame (`Drives.loading`): its peak force, m·a plus its slide's friction
    (the check's own figures: m its moved mass and, driven by its belt, the band's, all of which moves at its speed),
    at the moved parts' centre along the slide: short. also the weight along a slide off level and its `force=` along
    the slide: what the drive pushes through its screw or belt into the frame. Batch 7 (audit I1): a counterbalance
    (`counter=`) is not taken off: it reacts on the frame through its own anchor, relieving the screw, not the frame,
    so the frame carries m·(g + a) + friction + the force whatever it is (drives' thrust, torque and holding rules
    count it). None for a screw drive's rule: its torque gives the load, once (R1)."""
    if decl.rule:
        return None
    axis = _axis(node, decl, reader)  # drives' own figures: the moved mass, friction, weight and force along it
    _, centre = mass_and_centre([n for p in decl.slide.moving for n in reader.nodes(p)], reader.profile)
    v = np.asarray(axis.v, float)
    peak = axis.grams / 1000 * decl.accel.value / 1000 + axis.fric + axis.rise + axis.external
    words = "m·a + friction"
    if axis.rise:
        words += " + the weight along it"
    if axis.external:
        words += " + its force= along the slide"
    if decl.counter is not None and decl.counter.value > 0:
        words += ("; its counter= relieves the screw, not the frame" if axis.rise else
                  "; its counter= not counted: the slide is level, with no weight along it to offset")
    label = decl.label
    return Acting(f"{label}'s peak", "short",
                  [PointLoad(unit_of(node, decl.slide.part), np.asarray(centre, float), peak * v, np.zeros(3), "short",
                             label, f"{label}'s peak {_n(peak)} ({words})")])
