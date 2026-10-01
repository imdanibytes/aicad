"""A cable clip for a desk edge, modelled in its print orientation: on its side, the C profile in the layers
(x into the desk, y across the desk's thickness), the width up z, so the jaws flex along the layers.

A C clamp for a 25mm desk, and on its spine a round channel for one cable with a snap-in slot narrower
than the cable, facing away from the desk."""
from aicad import Chamfer, Extrude, Length, Part, Sketch, check, min_wall, mm


class CableClip(Part):
    desk: Length = 25 * mm  # the desk's thickness: the jaws' gap
    width: Length = 20 * mm  # along the desk edge (z when printed)
    jaw_depth: Length = 30 * mm  # how far the jaws reach over the desk
    jaw_t: Length = 4 * mm
    spine_t: Length = 4 * mm
    cable: Length = 6 * mm  # the cable's diameter
    play: Length = 1 * mm  # the channel's bore over the cable
    channel_wall: Length = 2.5 * mm
    slot: Length = 4.5 * mm  # the snap-in slot: narrower than the cable

    def build(self):
        d, jt, st, j = self.desk, self.jaw_t, self.spine_t, self.jaw_depth
        # the C: spine on the left (x from -spine_t to 0), the desk gap between the jaws (y 0 to desk)
        self.clamp = Extrude(
            Sketch.path(start=(-st, -jt)).line_to((j, -jt)).line_to((j, 0 * mm)).line_to((0 * mm, 0 * mm))
            .line_to((0 * mm, d)).line_to((j, d)).line_to((j, d + jt)).line_to((-st, d + jt)).close(),
            self.width)
        bore_r = (self.cable + self.play) / 2
        ring_r = bore_r + self.channel_wall
        cx, cy = -st - ring_r + 0.5 * mm, d / 2  # the ring's centre, overlapping the spine by 0.5mm
        self.channel = Extrude(Sketch.circle(ring_r).on(self.origin, offset=(cx, cy)), self.width)
        # cuts run in from above the part, overshooting it by 1mm each end so none lies on a face of the body
        self.bore = Extrude(Sketch.circle(bore_r).on(self.origin, offset=(cx, cy), lift=self.width + 1 * mm), self.width + 2 * mm, cut=True)
        self.opening = Extrude(Sketch.rect(ring_r + 2 * mm, self.slot).on(self.origin, offset=(cx - ring_r / 2 - 1 * mm, cy), lift=self.width + 1 * mm),
                               self.width + 2 * mm, cut=True)

    def checks(self):
        yield min_wall()
        yield check("the slot is narrower than the cable", self.slot < self.cable)
        yield check("the jaws reach over the desk by at least its thickness", self.jaw_depth >= self.desk)
        yield check("the slot opening is wider than the channel wall is thick",
                    self.slot > self.channel_wall)


__main_part__ = CableClip
