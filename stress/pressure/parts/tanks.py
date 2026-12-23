"""Pressure in shapes with a formula: a pipe (Lame), a flat-walled tank (a clamped plate), a tank with a weak seam."""
from aicad import Assembly, Box, Cylinder, Datum, Extrude, Holes, Length, Part, Pressure, Sketch, bar, mm
from aicad.kits import fluid

__main_part__ = None

EXPECT = {
    # hoop p r / t = 2MPa x 20/3 -> Lame p (ro2+ri2)/(ro2-ri2) = 2 x (529+400)/(129) = 14.4MPa; 276/4 = 69
    "Pipe -o pressure=20bar": dict(ok=True, note="14.4MPa by Lame; 6061 yields at 276, a quarter is 69"),
    "Pipe -o pressure=120bar": dict(ok=False, note="86MPa by Lame"),
    # 200mm square clamped plate 3 thick at 1bar: 0.3078 x 0.1 x 200^2/3^2 = 137MPa; 
    "FlatTank -o pressure=0.3bar": dict(ok=True, note="41MPa at the plate's edge"),
    "FlatTank -o pressure=1bar": dict(ok=False, note="137MPa at the plate's edge: over 69, though a tube that size would hold"),
    "FlatTank -o pressure=2.2bar": dict(ok=False, note="300MPa: it yields and bulges"),
    # a duct 100mm square inside, 1m long, 3mm walls: a long plate, p b2/2 t2 = 0.1 x 1e4 / 18 x 1 = 55.6MPa a bar
    "Duct -o pressure=1bar": dict(ok=True, note="55.6MPa at the long edges"),
    "Duct -o pressure=2.5bar": dict(ok=False, note="139MPa at the long edges, twice the 69 allowed"),
    # an end cap 3mm thick on a 40mm pipe with 8mm walls: cap 0.75 p r2/t2 = 33 p
    "ThinCap -o pressure=10bar": dict(ok=True, note="cap 33MPa clamped"),
    "ThinCap -o pressure=40bar": dict(ok=False, note="cap 133MPa clamped; the 8mm tube wall reads 13"),
}


class PipeBody(Part):
    def build(self):
        self.body = Cylinder(23 * mm, 200 * mm)
        self.bore = Holes(40 * mm, until="all").through(self.body.top)
        self.fa = Datum.frame(at=(0 * mm, 0 * mm, 200 * mm))
        self.fb = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("a", self.fa)
        self.port("b", self.fb)


class Pipe(Assembly):
    pressure: Pressure = 20 * bar

    def build(self):
        self.pipe = PipeBody()

    def checks(self):
        a, b = fluid.opening(self.pipe.a, 46 * mm), fluid.opening(self.pipe.b, 46 * mm)
        yield fluid.passages_ok(a, b)
        yield fluid.walls_ok(a, b, pressure=self.pressure)


class TankBody(Part):
    def build(self):
        self.body = Box(206 * mm, 206 * mm, 206 * mm)
        self.neck = Cylinder(10 * mm, 10 * mm).on(self.body.top)
        self.neck_frame = Datum.frame(at=(0 * mm, 0 * mm, 216 * mm))
        self.ceiling = Datum.offset(self.origin, 203 * mm)
        self.hollow = Extrude(Sketch.rect(200 * mm, 200 * mm).on(self.ceiling), 200 * mm, cut=True)
        self.bore = Holes(10 * mm, 14 * mm).through(self.neck.top)
        self.port("neck_end", self.neck_frame)


class FlatTank(Assembly):
    pressure: Pressure = 1 * bar

    def build(self):
        self.tank = TankBody()

    def checks(self):
        a = fluid.opening(self.tank.neck_end, 20 * mm)
        yield fluid.passages_ok(a)
        yield fluid.walls_ok(a, pressure=self.pressure)


class CapBody(Part):
    def build(self):
        self.body = Cylinder(28 * mm, 200 * mm)
        self.bore = Holes(40 * mm, 197 * mm).through(self.body.top)
        self.mouth_frame = Datum.frame(at=(0 * mm, 0 * mm, 200 * mm))
        self.port("mouth", self.mouth_frame)


class ThinCap(Assembly):
    pressure: Pressure = 10 * bar

    def build(self):
        self.pipe = CapBody()

    def checks(self):
        a = fluid.opening(self.pipe.mouth, 56 * mm)
        yield fluid.passages_ok(a)
        yield fluid.walls_ok(a, pressure=self.pressure)


class DuctBody(Part):
    def build(self):
        self.body = Box(1006 * mm, 106 * mm, 106 * mm)
        self.neck = Cylinder(10 * mm, 10 * mm).on(self.body.top)
        self.neck_frame = Datum.frame(at=(0 * mm, 0 * mm, 116 * mm))
        self.ceiling = Datum.offset(self.origin, 103 * mm)
        self.hollow = Extrude(Sketch.rect(1000 * mm, 100 * mm).on(self.ceiling), 100 * mm, cut=True)
        self.bore = Holes(10 * mm, 14 * mm).through(self.neck.top)
        self.port("neck_end", self.neck_frame)


class Duct(FlatTank):
    def build(self):
        self.tank = DuctBody()
