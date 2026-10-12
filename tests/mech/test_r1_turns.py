"""Three-axis travel and the tool's reach (R1 spec §4, §7): turns over N slides (each pair along the motion it has
relative to the other, the box's lines the product of each slide's), the cutter allowed into a sacrificial part up to
a depth (allow=), covers: a tip reaching a rectangle over its slides. A mill in miniature: a table on y carrying a
spoilboard, a head on x carrying a pin (the cutter, its tip 14mm over the board) on a z slide."""
import pytest

from aicad import Assembly, Box, Cylinder, Datum, Length, Part, build, mm, xyz
from aicad.kits import mech


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"
    size: Length = 10 * mm

    def build(self):
        self.body = Box(self.size, self.size, self.size)


class Board(Part):
    process = "cnc"
    material = "mdf"

    def build(self):
        self.body = Box(120 * mm, 120 * mm, 6 * mm)
        self.port("face", self.body.top)


class Pin(Part):
    """A cutter: a 6mm pin 30 long hanging down from z = 0, its tip at z = -30."""

    process = "none"
    material = "steel"

    def build(self):
        self.body = Cylinder(3 * mm, 30 * mm).at(0 * mm, 0 * mm, -30 * mm)
        self.tip_frame = Datum.frame(at=(0 * mm, 0 * mm, -30 * mm), normal="-z")
        self.port("tip", self.tip_frame)


class Mill(Assembly):
    z_low = -10 * mm  # the z slide's low end: the pin's tip that far below where it is built
    reach = 40 * mm  # each of x and y moves +/- this
    allow = None

    def build(self):
        self.table = Block(size=20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.board = Board()  # its face at z 6
        self.head = Block(size=15 * mm).at(0 * mm, 0 * mm, 60 * mm)
        self.pin = Pin().at(0 * mm, 0 * mm, 50 * mm)  # its tip at z 20, 14 over the board
        self.post = Block(size=8 * mm).at(80 * mm, 0 * mm, 0 * mm)  # still, off the board's corner

    def slides(self):
        r = self.reach
        y = mech.Slide(self.table, along="+y", range=(-r, r), at=0 * mm, carried=[self.board])
        x = mech.Slide(self.head, along="+x", range=(-r, r), at=0 * mm, carried=[self.pin])
        z = mech.Slide(self.pin, along="+z", range=(self.z_low, 0 * mm), at=0 * mm)
        return x, y, z

    def checks(self):
        x, y, z = self.slides()
        allow = None if self.allow is None else [(self.pin, self.board, self.allow)]
        yield mech.turns(self, [x, y, z], allow=allow, name="three")


def _check(name="three", base=None, **attrs):
    return next(c for c in build(type("M", (base or Mill,), attrs)()).checks if c.name == name)


def test_three_slides_sweep_their_box():
    c = _check()
    assert c.passed, c.message
    assert "along head" in c.message and "over head and table" in c.message and "over head, table and pin" in \
        c.message, c.message


def test_the_cutter_plunging_into_the_board_is_a_collision():
    c = _check(z_low=-15 * mm)  # its tip 1mm into the board at the bottom of z
    assert not c.passed and "m.board and m.pin touch or overlap" in c.message, c.message
    assert c.message.startswith("at head at -40mm, table at -40mm, pin at -15mm")


def test_allowed_into_the_spoilboard_up_to_a_depth():
    ok = _check(z_low=-15 * mm, allow=2 * mm)
    assert ok.passed and "pin may enter board up to 2mm (allow=)" in ok.message, ok.message
    deep = _check(z_low=-15 * mm, allow=0.5 * mm)
    assert not deep.passed and "pin enters board deeper than the 0.5mm allowed (turns allow=): raise the cutter (a " \
                               "shorter stickout, Slide range=), or allow it deeper" in deep.message, deep.message


class Tower(Mill):
    """A tower on the table in the head's way: x and y meet it, z does not move either."""

    def build(self):
        super().build()
        self.tower = Block(size=10 * mm).at(30 * mm, 30 * mm, 55 * mm)

    def slides(self):
        x, y, z = super().slides()
        y = mech.Slide(self.table, along="+y", range=(-40 * mm, 40 * mm), at=0 * mm,
                       carried=[self.board, self.tower])
        return x, y, z

    def checks(self):
        x, y, z = self.slides()
        yield mech.turns(self, [x, y, z], name="three")
        yield mech.turns(self, [x, y], name="two")


def test_three_slides_find_what_the_rectangle_finds():
    """R1 §7: a pair two slides move meets where the two-slide rectangle meets it, at the same place."""
    three, two = (c for c in build(Tower()).checks if c.name in ("three", "two"))
    assert not three.passed and not two.passed
    assert "at head at 28.75mm, table at -40mm, pin at 0mm, tower.head and tower.tower" in three.message, three.message
    assert "at head at 28.75mm, table at -40mm, tower.head and tower.tower" in two.message, two.message
    assert three.location == pytest.approx(two.location)


@pytest.mark.parametrize("allow, words", [
    ([(None, None, 2 * mm)], "turns allow: expected a child Part like self.lid"),
    ("board", "turns allow: each item is (cutter, part, depth)"),
])
def test_allow_takes_cutter_part_depth(allow, words):
    class Bad(Mill):
        def checks(self):
            x, y, z = self.slides()
            yield mech.turns(self, [x, y, z], allow=allow if allow != "board" else [self.board])

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert words in c.message, c.message


def test_a_cutter_with_no_tip_is_refused():
    class Bad(Mill):
        def checks(self):
            x, y, z = self.slides()
            yield mech.turns(self, [x, y, z], allow=[(self.head, self.board, 1 * mm)])

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert "head has no tip port" in c.message, c.message


class Cover(Mill):
    def checks(self):
        x, y, z = self.slides()
        yield mech.covers(self.pin.tip, self.board.face, by=[x, y, z])
        yield mech.covers(self.pin.tip, (xyz(x=-30 * mm, y=-30 * mm, z=6 * mm), xyz(x=30 * mm, y=30 * mm, z=6 * mm)),
                          by=[x, y], on=self.board, name="corners")


def test_covers_names_the_shortfall_on_each_side():
    c, corners = (c for c in build(type("C", (Cover,), {"reach": 40 * mm})()).checks if c.name.startswith(("cov",
                                                                                                         "corn")))
    assert not c.passed and "short 20mm on -x; short 20mm on +x; short 20mm on -y; short 20mm on +y" in c.message
    assert "pin.tip does not reach all of board.face (120mm x 120mm) over head -40mm to 40mm, table -40mm to 40mm" \
        in c.message and "lengthen the slides' ranges (head, table: Slide range=), or a smaller area" in c.message
    assert corners.passed and "to spare 10mm on -x, 10mm on +x, 10mm on -y, 10mm on +y" in corners.message


def test_covers_passes_with_the_spare_and_leaves_out_a_slide_along_the_normal():
    c = next(c for c in build(type("C", (Cover,), {"reach": 70 * mm})()).checks if c.name.startswith("cov"))
    assert c.passed and "to spare 10mm on -x, 10mm on +x, 10mm on -y, 10mm on +y" in c.message, c.message
    assert "pin: no travel across the area" in c.message, c.message


@pytest.mark.parametrize("area, words", [
    ("pin.tip", "covers area is a face port (self.spoilboard.top) or two corners"),
    ("box", "span a box, not a rectangle"),
])
def test_covers_refuses_what_is_not_an_area(area, words):
    class Bad(Mill):
        def checks(self):
            x, y, z = self.slides()
            if area == "box":
                yield mech.covers(self.pin.tip, (xyz(x=-30 * mm, y=-30 * mm, z=0 * mm),
                                                 xyz(x=30 * mm, y=30 * mm, z=6 * mm)), by=[x, y])
            else:
                yield mech.covers(self.pin.tip, self.pin.tip, by=[x, y])

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert words in c.message, c.message


@pytest.mark.parametrize("call, words", [
    (lambda s, x, y, z: mech.turns(s, [x, y, z], allow=[(s.pin, s.board, 0 * mm)]),
     "turns allow depth is how far the cutter may enter, over 0"),
    (lambda s, x, y, z: mech.turns(s.head, s.pin, allow=[(s.pin, s.board, 1 * mm)]), "turns allow= is for slides"),
])
def test_allow_wants_a_depth_and_slides(call, words):
    class Bad(Mill):
        def checks(self):
            yield call(self, *self.slides())

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert words in c.message, c.message


def test_allow_takes_a_tuple_of_triples_or_one():
    for allow in (lambda s: ((s.pin, s.board, 2 * mm),), lambda s: (s.pin, s.board, 2 * mm)):
        class Ok(Mill):
            z_low = -15 * mm

            def checks(self):
                yield mech.turns(self, list(self.slides()), allow=allow(self), name="three")

        c = next(c for c in build(Ok()).checks if c.name == "three")
        assert c.passed and "pin may enter board up to 2mm (allow=)" in c.message, c.message


@pytest.mark.parametrize("depth, passed", [(None, False), (2 * mm, True), (0.5 * mm, False)])
def test_one_slide_takes_allow_too(depth, passed):
    class Plunge(Mill):
        z_low = -15 * mm

        def checks(self):
            z = self.slides()[2]
            yield mech.turns(self, z, allow=None if depth is None else [(self.pin, self.board, depth)], name="z")

    c = next(c for c in build(Plunge()).checks if c.name == "z")
    assert c.passed == passed, c.message
    words = {None: "at pin at -15mm, plunge.pin and plunge.board touch or overlap", 2: "pin may enter board up to 2mm",
             0.5: "at pin at -15mm, pin enters board deeper than the 0.5mm allowed"}[depth and depth.value]
    assert words in c.message, c.message


# --- A1: allow= and covers name a sub-assembly's parts and motions through its exports, as every check does ------


class Bed(Assembly):
    """The y axis on its own: a table carrying the spoilboard over +/-70mm; it exports its travel, not its board."""

    def build(self):
        self.table = Block(size=20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.board = Board()
        self.slide = mech.Slide(self.table, along="+y", range=(-70 * mm, 70 * mm), at=0 * mm, carried=[self.board])
        self.port("travel", self.slide)


class BedOut(Bed):
    def build(self):
        super().build()
        self.port("board", self.board)


class Head(Assembly):
    """The x and z axes on their own: a carriage on x carrying the pin, the pin on z 15mm down (its tip 1mm into the
    board); it exports both travels, the pin and the pin's tip (forwarded: it moves as the pin, on both slides)."""

    def build(self):
        self.carriage = Block(size=15 * mm).at(0 * mm, 0 * mm, 10 * mm)
        self.pin = Pin()
        self.x_slide = mech.Slide(self.carriage, along="+x", range=(-70 * mm, 70 * mm), at=0 * mm, carried=[self.pin])
        self.z_slide = mech.Slide(self.pin, along="+z", range=(-15 * mm, 0 * mm), at=0 * mm)
        self.port("x_travel", self.x_slide)
        self.port("z_travel", self.z_slide)
        self.port("pin", self.pin)
        self.port("tip", self.pin.tip)


class Machine(Assembly):
    bed = Bed

    def build(self):
        self.y = self.bed()
        self.head = Head().at(0 * mm, 0 * mm, 50 * mm)

    def checks(self):
        slides = [self.head.x_travel, self.y.travel, self.head.z_travel]
        yield mech.turns(self, slides, allow=[(self.head.pin, self.y.board, 2 * mm)], name="three")
        yield mech.covers(self.head.tip, self.y.board.face, by=slides, name="covers")


def test_allow_and_covers_name_a_sub_assemblys_parts_through_its_exports():
    hidden = {c.name: c for c in build(Machine()).checks if c.name in ("three", "covers")}
    assert len(hidden) == 2, hidden
    for c in hidden.values():
        assert c.status == "fail" and c.code == "encapsulation", (c.name, c.code, c.message)
        assert 'add self.port("board", self.board) in Bed.build()' in c.message, c.message
    out = {c.name: c for c in build(type("M", (Machine,), {"bed": BedOut})()).checks if c.name in ("three", "covers")}
    assert out["three"].passed and "head.pin may enter y.board up to 2mm (allow=)" in out["three"].message, \
        out["three"].message
    covers = out["covers"]
    assert covers.passed and "head.tip reaches all of y.board.face (120mm x 120mm) over head.carriage -70mm to 70mm, " \
                             "y.table -70mm to 70mm: to spare 10mm on -x, 10mm on +x, 10mm on -y, 10mm on +y; " \
                             "head.pin: no travel across the area" in covers.message, covers.message


class LooseBed(Bed):
    """A bed that exports its board but not its travel."""

    def build(self):
        self.table = Block(size=20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.board = Board()
        self.slide = mech.Slide(self.table, along="+y", range=(-70 * mm, 70 * mm), at=0 * mm, carried=[self.board])
        self.port("board", self.board)


def test_covers_refuses_a_slide_its_sub_assembly_does_not_export():
    class Reach(Machine):
        bed = LooseBed

        def checks(self):
            yield mech.covers(self.head.tip, self.y.board.face, by=[self.head.x_travel, self.y.slide], name="covers")

    [c] = [c for c in build(Reach()).checks if c.name == "covers"]
    assert c.status == "fail" and c.code == "encapsulation", (c.code, c.message)
    assert 'self.port("travel", self.slide) in LooseBed.build()' in c.message, c.message


# --- batch 4 (T9 concern): a sacrificial part given as a part pattern or a sub-assembly: each of its parts ----------


class Halves(Assembly):
    """A spoilboard of two boards side by side, as a sub-assembly."""

    def build(self):
        self.left = Board().at(-60 * mm, 0 * mm, 0 * mm)
        self.right = Board().at(60 * mm, 0 * mm, 0 * mm)


class Split(Mill):
    """The mill's spoilboard as two boards side by side, x -120 to 120: a part pattern, or the sub-assembly `Halves`;
    no post (the right board would stand on it)."""

    bed = "pattern"

    def build(self):
        self.table = Block(size=20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.board = Board().at_each([xyz(x, 0 * mm, 0 * mm) for x in (-60 * mm, 60 * mm)]) if self.bed == "pattern" \
            else Halves()
        self.head = Block(size=15 * mm).at(0 * mm, 0 * mm, 60 * mm)
        self.pin = Pin().at(0 * mm, 0 * mm, 50 * mm)


@pytest.mark.parametrize("bed", ["pattern", "assembly"])
def test_allow_into_a_pattern_or_a_sub_assembly_is_into_each_of_its_parts(bed):
    """The allow matched whole parts by identity: a pattern's or a sub-assembly's parts never matched it, so the pin
    entering them failed as a plain collision."""
    plain = _check(z_low=-15 * mm, bed=bed, base=Split)
    assert not plain.passed and "touch or overlap" in plain.message, plain.message
    ok = _check(z_low=-15 * mm, allow=2 * mm, bed=bed, base=Split)
    assert ok.passed and "pin may enter board up to 2mm (allow=)" in ok.message, ok.message
    deep = _check(z_low=-15 * mm, allow=0.5 * mm, bed=bed, base=Split)
    assert not deep.passed and "pin enters board deeper than the 0.5mm allowed (turns allow=)" in deep.message, \
        deep.message
