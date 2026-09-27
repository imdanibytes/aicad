"""A desk-edge cable clip: a C-shaped clamp that grips a 25mm desk edge,
with a round cable channel through the bottom jaw.

Honest approximation, missing the snap-in slot: aicad's public API (Box,
Cylinder, Fillet, Shell, Holes) has no boolean subtract for arbitrary
shapes, no non-circular hole cross-section, and no way to say "cut a slot
between these two features". The natural workaround -- a row of
overlapping round Holes, narrower than the cable, drilled from the jaw's
underside up into the round channel, so they fuse into one slot -- was
tried here and failed at every spacing/depth combination attempted, with
the kernel reporting "splits the body into N pieces" or "boolean cut
failed: result is not a valid solid" (see practice/REPORT.md). That is a
real OpenCascade robustness limit on near-coincident cutting tools, not
just a wrong parameter. So this build has the round cable channel only;
the snap-fit opening is left out rather than faked with a shape that isn't
actually a working snap slot."""
from aicad import Box, Fillet, Holes, Length, Part, build, check, min_wall, mm


class CableClip(Part):
    desk_thickness: Length = 25 * mm  # gap between the jaws
    jaw_depth: Length = 18 * mm  # how far each jaw reaches over/under the desk
    jaw_height: Length = 7 * mm  # thickness of each jaw
    back_thickness: Length = 4 * mm  # the spine against the desk edge
    width: Length = 20 * mm  # clip length, along the cable

    cable_d: Length = 6 * mm  # the cable channel
    slot_w: Length = 4.5 * mm  # the snap slot: narrower than the cable

    def build(self):
        self.back = Box(self.back_thickness, self.width, self.desk_thickness)
        self.top_jaw = Box(self.jaw_depth, self.width, self.jaw_height).on(
            self.back.top, offset=(self.jaw_depth / 2 - self.back_thickness / 2, 0 * mm)
        )
        self.bottom_jaw = Box(self.jaw_depth, self.width, self.jaw_height).on(
            self.back.bottom, offset=(-(self.jaw_depth / 2 - self.back_thickness / 2), 0 * mm)
        )
        self.top_fillet = Fillet(1.5 * mm, edges_between=(self.back.front, self.top_jaw.bottom))
        self.bottom_fillet = Fillet(1.5 * mm, edges_between=(self.back.front, self.bottom_jaw.top))

        # The round cable channel: drilled along the jaw's length (through
        # its two end faces), centred over the jaw's reach.
        self.channel = Holes(
            self.cable_d, at=[(self.jaw_depth / 2 - self.back_thickness / 2, 0 * mm)]
        ).through(self.bottom_jaw.left)

        # No snap slot: see the module docstring. A row of overlapping
        # Holes narrower than the channel (self.slot_w), drilled from
        # bottom_jaw.bottom up into the channel, was the intended feature
        # here but consistently failed as invalid-solid / split-body.

    def checks(self):
        yield min_wall()
        yield check("channel is sized for the cable", self.cable_d > 0 * mm)


if __name__ == "__main__":
    print(build(CableClip()))
