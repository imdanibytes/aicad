"""A valve spring: a music-wire helix between the head's spring pocket floor and its valve's retainer, a
`mech.SpringBetween` member: the kernel draws it between the two (the tube its coils fill: the stem, the guide, the
seal and the retainer's boss stand inside it) at its installed length with the valve shut, and every sweep and
animation frame re-solves it at the pose's lift, swept against everything but its two seats. Bought. Its rate, preload
and coil bind are the cam drive's checks (`mech.CamFollower(spring=SPRING, installed=SPRING_INSTALLED)`, the same
spec)."""
from aicad.kits import mech
from model.valvetrain.dims import SPRING


class ValveSpring(mech.SpringBetween):
    """`ValveSpring(seat, retainer)`: SPRING between the pocket floor's frame port `seat` and the retainer's `retainer`
    (its spring port, forwarded by its valve set)."""

    def __init__(self, seat, retainer):
        super().__init__(SPRING, seat, retainer)

    @property
    def designation(self) -> str:
        s = SPRING
        return (f"valve spring, {s.d.value:g}mm wire, {s.D.value:g}mm mean, {s.active:g} active coils, free "
                f"{s.free.value:g}mm, ground ends")
