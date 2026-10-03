"""Option 2 for the pipe flange, modelled to compare with the weld neck: a DN25 PN16
slip-on flange (EN 1092-1 type 01/02 family) with the same disc, bolt circle and raised face
as `pipe_flange.py`, but a short straight hub bored to the pipe's outside diameter plus a
clearance (the pipe slides in, and is fillet-welded inside and out). Its hub numbers are typical:
44mm across, 12mm tall. It is not the design chosen (see `pipe_flange.py`): it is here so
`aicad compare parts/pipe_flange.py parts/pipe_flange_slip_on.py --root ...` can cite the two."""
from aicad import Datum, Holes, Part, Revolve, Sketch, clearance, deg, min_wall, mm, polar

from parts.pipe_flange import (DN25_C, DN25_D, DN25_K, DN25_N, DN25_RF_D, DN25_RF_H, M12, PIPE_OD)

SLIP_CLEARANCE = 0.5 * mm  # the bore over the pipe's outside diameter (typical)
HUB_D = 44 * mm  # a short straight hub (typical)
HUB_H = 12 * mm  # (typical)


class SlipOnFlange(Part):
    def build(self):
        bore = (PIPE_OD + SLIP_CLEARANCE) / 2  # bored to take the pipe
        z_disc = HUB_H
        z_face = z_disc + DN25_C
        z_top = z_face + DN25_RF_H
        self.axis = Datum.axial("+z")
        section = (Sketch.path(start=(bore, 0 * mm))
                   .line_to((HUB_D / 2, 0 * mm), key="hub_end")
                   .line_to((HUB_D / 2, z_disc), key="hub")
                   .line_to((DN25_D / 2, z_disc), key="back")
                   .line_to((DN25_D / 2, z_face), key="rim")
                   .line_to((DN25_RF_D / 2, z_face), key="face")
                   .line_to((DN25_RF_D / 2, z_top), key="raised_edge")
                   .line_to((bore, z_top), key="seal")
                   .close(key="bore"))
        self.body = Revolve(section.on(self.axis), axis="v")
        self.bolts = Holes(clearance(M12), at=polar(DN25_N, DN25_K / 2, start=180 * deg / DN25_N)).through(
            self.body.side["face"])
        self.port("seal_face", self.body.side["seal"], load="down")
        self.port("fixings", self.bolts, hardware=M12)

    def checks(self):
        yield min_wall(0.8 * mm)


__main_part__ = SlipOnFlange
