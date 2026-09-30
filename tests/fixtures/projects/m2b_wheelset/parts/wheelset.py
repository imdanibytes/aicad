"""A 1:8 wheelset: two wheels pressed onto an axle, back faces 170mm apart
(1360mm full size), so the flanges run 1.3mm of play inside the 179mm
gauge. The wheel bores are a press fit on the axle's seats: `fit(seat,
"press")` takes the project's `[fits] press` allowance, which the M3a
resin fit coupon will calibrate."""
from aicad import Assembly, Length, check, fit, joint, mm
from parts.axle import Axle
from parts.wheel import Wheel


class Wheelset(Assembly):
    tread: Length = 115 * mm
    back_to_back: Length = 170 * mm
    seat: Length = 24 * mm

    def build(self):
        self.axle = Axle(back_to_back=self.back_to_back, seat=self.seat)
        bore = fit(self.seat, "press")
        self.left_wheel = Wheel(tread=self.tread, bore=bore)
        self.right_wheel = Wheel(tread=self.tread, bore=bore)
        joint(self.axle.left, self.left_wheel.back)  # each back face on its seat's inner end, facing in
        joint(self.axle.right, self.right_wheel.back)
        self.port("axis", self.axle.axis)
        self.port("left_flange", self.left_wheel.flange)
        self.port("right_flange", self.right_wheel.flange)

    def checks(self):
        bore = fit(self.seat, "press")
        yield check("the wheels are a press fit on the seats", bore < self.seat, measured=bore, expected=f"< {self.seat}")
