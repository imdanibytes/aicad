"""A 1:8 wheelset: two wheels pressed onto an axle, back faces 170mm apart
(1360mm full size), so the flanges run 1.3mm of play inside the 179mm
gauge. The wheel bores are the axle's seat less the press allowance
measured on the resin fit coupon."""
from aicad import Assembly, Length, check, joint, mm
from parts.axle import Axle
from parts.wheel import Wheel


class Wheelset(Assembly):
    tread: Length = 115 * mm
    back_to_back: Length = 170 * mm
    seat: Length = 24 * mm
    # the bore's interference on the seat, measured on the resin fit coupon; fit() takes only a catalog bearing,
    # so a plain shaft seat cannot read the project's [fits] press allowance (friction log)
    press: Length = 0.1 * mm

    def build(self):
        self.axle = Axle(back_to_back=self.back_to_back, seat=self.seat)
        bore = self.seat - self.press
        self.left_wheel = Wheel(tread=self.tread, bore=bore)
        self.right_wheel = Wheel(tread=self.tread, bore=bore)
        joint(self.axle.left, self.left_wheel.back)  # each back face on its seat's inner end, facing in
        joint(self.axle.right, self.right_wheel.back)
        self.port("axis", self.axle.axis)

    def checks(self):
        yield check("the wheels are a press fit on the seats", 0 * mm < self.press < 0.2 * mm)
