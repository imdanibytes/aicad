"""A printed snap clip and the catch it snaps past, judged on the way in and on the way out.

The clip lies flat on the bed, so its arm bends within its layers and not across them: stood on end, its layers would part
at the root. Every edge that slides on another is drawn rounded, as a printer makes it. `overload.push` moves the clip by its
root, the catch held, and follows both as they press on each other. Three things are asked of it: a finger pushes it home, it
holds against a pull, and neither part uses all of its strength on the way."""
from math import radians, tan

from aicad import Assembly, Extrude, Length, N, Part, Sim, Sketch, given, limit, mm
from aicad.kits import overload


class Clip(Part):
    long: Length = 25 * mm  # the arm, from its root to its hook
    thick: Length = 2.4 * mm
    wide: Length = 6 * mm
    hook: Length = 1.3 * mm  # how far the hook stands out: what the arm must bend by
    edge: Length = 0.4 * mm  # the rounding of what slides
    LEAD, BACK = tan(radians(30)), tan(radians(45))  # the hook's slopes, on the way in and on the way out

    def build(self):
        h, top, r = self.thick, self.thick + self.hook, self.edge
        back = self.long + self.hook / self.BACK
        front = back + 1 * mm
        tip = front + self.hook / self.LEAD
        outline = (Sketch.path((-8 * mm, -4 * mm)).line_to((0 * mm, -4 * mm)).line_to((0 * mm, 0 * mm)).fillet(1.5 * mm)
                   .line_to((tip, 0 * mm)).line_to((tip, h)).fillet(r).line_to((front, top)).fillet(r)
                   .line_to((back, top)).fillet(r).line_to((self.long, h)).fillet(r)
                   .line_to((0 * mm, h)).fillet(1.5 * mm).line_to((0 * mm, h + 4 * mm)).line_to((-8 * mm, h + 4 * mm)).close(key="root"))
        self.body = Extrude(outline, self.wide)
        self.port("root", self.body.side["root"])


class Catch(Part):
    under: Length = 2.5 * mm  # where its lip's edge is, just over the clip's arm
    edge: Length = 0.4 * mm

    def build(self):
        r, low, high = self.edge, self.under, self.under + 5 * mm
        lip = (Sketch.path((0 * mm, high)).line_to((0 * mm, low)).fillet(r).line_to((3 * mm, low)).fillet(r)
               .line_to((3 * mm, high)).close(key="top"))
        self.body = Extrude(lip, 10 * mm)
        self.port("top", self.body.side["top"])


class Latch(Assembly):
    """The clip home, its hook behind the lip, and pulled back out."""

    before: Length = 0 * mm  # how far short of home the clip stands
    goes: Length = -5 * mm

    def build(self):
        self.clip = Clip().at(-self.before, 0 * mm, 0 * mm)
        self.catch = Catch().at(21.8 * mm, 0 * mm, -2 * mm)
        self.limits()

    def limits(self):
        limit(self, "push_peak", at_least=1.5 * N)
        limit(self, "push_used", at_most=1)

    def sims(self):
        yield Sim("moved", given(self.clip.root, moved=(self.goes, 0 * mm, 0 * mm)))

    def checks(self):
        yield overload.push(self.clip, self.catch, held=[self.catch.top], friction=0.3)


class PushedHome(Latch):
    """The same, from in front of the lip to home."""

    before: Length = 9 * mm
    goes: Length = 9 * mm

    def limits(self):
        limit(self, "push_peak", at_most=15 * N)
        limit(self, "push_used", at_most=1)


__main_part__ = Latch
