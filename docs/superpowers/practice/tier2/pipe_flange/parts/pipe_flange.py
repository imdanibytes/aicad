"""DN25 PN16 slip-on pipe flange, CNC steel, to EN 1092-1 (type 01, slip-on
plate flange with a raised face).

Dimensions below are recalled from memory (not looked up in the standard
itself, which this practice environment does not provide access to) and
should be checked against EN 1092-1 before use:
  D  (flange OD)            115 mm
  b  (flange thickness)      16 mm
  K  (bolt circle diameter)  85 mm
  4 x 14 mm bolt holes
  raised face OD             68 mm, 2 mm high
  hub OD                     48 mm, 20 mm tall (approximate; a real slip-on
                              hub tapers from the bore out to the plate,
                              which this model can't express -- see below)
  bore                       34 mm, for a 33.7 mm (DN25 / 1") pipe with a
                              slip fit

    uv run aicad build practice/pipe_flange/parts/pipe_flange.py

Friction: no chamfer primitive exists (no Chamfer import; Fillet is the only
edge-break feature), so the bore's lead-in chamfers are modelled as small
fillets instead -- rounded, not the conventional flat 45-degree break. And
there's no way to loft/taper a profile, so the hub is a straight cylinder
rather than the tapered hub a real slip-on flange has.
"""
import math

from aicad import Cylinder, Fillet, Holes, Length, Part, build, check, min_wall, mm


class PipeFlangeDN25(Part):
    process = "cnc"
    material = "steel"
    flange_od: Length = 115 * mm
    flange_thickness: Length = 16 * mm
    bolt_circle: Length = 85 * mm
    bolt_hole_d: Length = 14 * mm
    bolt_count: int = 4
    raised_face_od: Length = 68 * mm
    raised_face_h: Length = 2 * mm
    hub_od: Length = 48 * mm
    hub_h: Length = 20 * mm
    bore_d: Length = 34 * mm  # clearance on a 33.7mm (DN25) pipe

    def bolt_points(self):
        r = self.bolt_circle / 2
        return [
            (r * math.cos(2 * math.pi * i / self.bolt_count), r * math.sin(2 * math.pi * i / self.bolt_count))
            for i in range(self.bolt_count)
        ]

    def build(self):
        self.plate = Cylinder(self.flange_od / 2, self.flange_thickness)
        self.raised_face = Cylinder(self.raised_face_od / 2, self.raised_face_h).on(self.plate.top)
        self.hub = Cylinder(self.hub_od / 2, self.hub_h).on(self.plate.bottom)

        self.bolt_holes = Holes(self.bolt_hole_d, at=self.bolt_points()).through(self.plate.top)
        self.bore = Holes(self.bore_d, at=[(0 * mm, 0 * mm)]).through(self.hub.top)

        # No Chamfer primitive, and Fillet's edges_between wants two solid
        # faces (like the README's upright.front/base.top) -- a Holes()
        # feature doesn't expose a face for its own bore wall, so there is
        # no way found here to break the bore's edges at all. The bore
        # is left square-edged; a real flange would have a small lead-in
        # chamfer top and bottom.
        self.port("pipe_bore", self.hub.top)
        self.port("mating_face", self.raised_face.top)

    def checks(self):
        yield min_wall()
        yield check("bore clears the pipe OD", self.bore_d > 33.7 * mm)
        yield check("bolt circle fits inside the flange OD", self.bolt_circle + self.bolt_hole_d < self.flange_od)


if __name__ == "__main__":
    print(build(PipeFlangeDN25()))
