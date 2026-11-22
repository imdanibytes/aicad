"""The piston: a forged aluminium (AA 4032) slipper piston with a flat crown, three ring grooves, the skirt, and two
pin bosses bored for the floating gudgeon pin with a circlip groove in each. Turned about the bore's axis (its own y),
the bosses and the pin's bore along its own z."""
from aicad import Cylinder, Datum, Holes, Part, Revolve, Sketch, mm
from aicad.parts import circlip_groove
from model.dims import COMP_H
from model.pistons.dims import (
    BELT_INSIDE,
    BOSS_IN,
    BOSS_R,
    CLIP,
    CROWN_T,
    PIN_BORE,
    PIN_END,
    PIN_FLOAT,
    PISTON_D,
    RING_DEPTH,
    SKIRT_BELOW,
    SKIRT_WALL,
    groove_tops,
)


def profile():
    """The half-section, (radius, height) from the bore's axis and the pin's: crown, ring belt with its grooves, skirt
    and the cavity under the crown."""
    r = PISTON_D / 2
    path = Sketch.path(start=(0 * mm, COMP_H * mm)).line_to((r * mm, COMP_H * mm))
    inner = r - SKIRT_WALL
    belt_bottom = groove_tops()[-1][2] - groove_tops()[-1][1] - 1.0
    return (path.line_to((r * mm, -SKIRT_BELOW * mm))
            .line_to((inner * mm, -SKIRT_BELOW * mm))
            .line_to((inner * mm, (belt_bottom - 3) * mm))
            .line_to((BELT_INSIDE * mm, belt_bottom * mm))
            .line_to((BELT_INSIDE * mm, (COMP_H - CROWN_T) * mm))
            .line_to((0 * mm, (COMP_H - CROWN_T) * mm))
            .close())


class Piston(Part):
    material = "aluminium_4032"
    process = "turn"
    turn_axis = (0, 1, 0)  # turned about the bore's axis

    def build(self):
        self.body = Revolve(profile())
        self.port("crown", self.body.side[0])
        reach = PISTON_D / 2 - SKIRT_WALL + 0.5 - BOSS_IN  # each boss from its inner face into the skirt's wall
        self.boss_a = Cylinder(BOSS_R * mm, reach * mm).at(0 * mm, 0 * mm, BOSS_IN * mm)
        self.boss_b = Cylinder(BOSS_R * mm, reach * mm).at(0 * mm, 0 * mm, -(BOSS_IN + reach) * mm)
        # the ring grooves, turned after the bosses are forged (the oil groove runs past the bosses' tops)
        r = PISTON_D / 2
        for name, width, top in groove_tops():
            c = r - RING_DEPTH / 2 + 0.25
            setattr(self, f"{name}_groove", Revolve(Sketch.rect((RING_DEPTH + 0.5) * mm, width * mm).at(
                c * mm, (top - width / 2) * mm), offset=-c * mm, cut=True))
        self.pin_at = Datum.frame(at=(0 * mm, 0 * mm, (PISTON_D / 2 + 1) * mm), normal="+z")
        self.pin_bore = Holes(PIN_BORE * mm, until="all").through(self.pin_at)
        self.fit(self.pin_bore, "H6")
        end = PISTON_D / 2
        circlip_groove(self, "clip_a", CLIP, z=(PIN_END + PIN_FLOAT) * mm, end=end * mm)
        width = _groove_width()
        circlip_groove(self, "clip_b", CLIP, z=-(PIN_END + PIN_FLOAT + width) * mm, end=-end * mm)
        self.allow("turn-off-axis", reason="the pin bosses' bore and circlip grooves are bored across the piston in a "
                   "second setup (a boring fixture), the bosses forged")


def _groove_width() -> float:
    from aicad.parts import circlip

    return circlip(CLIP).m.value
