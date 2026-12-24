"""Three-axis travel and the tool's reach (R1 spec §4, §7): turns over N slides (each pair along the motion it has
relative to the other, the box's lines the product of each slide's), the cutter allowed into a sacrificial part up to
a depth (allow=), covers: a tip reaching a rectangle over its slides. A mill in miniature: a table on y carrying a
spoilboard, a head on x carrying a pin (the cutter, its tip 14mm over the board) on a z slide."""
import pytest

from aicad import Assembly, Box, Cylinder, Datum, Length, Part, build, deg, mm, xyz
from aicad.kits import mech
from tests.helpers import counted, swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep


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
        yield mech.turns_ok(self, [x, y, z], allow=allow, name="three")


def _check(name="three", base=None, **attrs):
    return next(c for c in build(type("M", (base or Mill,), attrs)()).checks if c.name == name)


def test_three_slides_sweep_their_box():
    c = _check()
    assert c.passed, c.message
    assert "along head" in c.message and "over head and table" in c.message and "over head, table and pin" in \
        c.message, c.message


def test_what_a_slide_moves_is_read_once_however_many_parts_there_are(monkeypatch):
    from collections import Counter

    from aicad.kits.mech import checks

    class Yard(Mill):
        posts = 1

        def build(self):
            super().build()
            self.more = [self.add(f"more_{i}", Block(size=2 * mm).at(200 * mm, 10 * i * mm, 0 * mm))
                         for i in range(self.posts)]

    steps = Counter()
    counted(monkeypatch, steps, checks, "leaf_parts")
    asked = []
    for n in (1, 20):
        steps.clear()
        yard = type("Y", (Yard,), {"posts": n})()
        yard.record()
        [swept] = yard.checks()
        asked.append(steps["leaf_parts"])
        assert sum(len(one.pairs) for one in swept.sweeps) >= 4 * n
    assert asked[0] == asked[1] > 0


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
        yield mech.turns_ok(self, [x, y, z], name="three")
        yield mech.turns_ok(self, [x, y], name="two")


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
            yield mech.turns_ok(self, [x, y, z], allow=allow if allow != "board" else [self.board])

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert words in c.message, c.message


def test_a_cutter_with_no_tip_is_refused():
    class Bad(Mill):
        def checks(self):
            x, y, z = self.slides()
            yield mech.turns_ok(self, [x, y, z], allow=[(self.head, self.board, 1 * mm)])

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert "head has no tip port" in c.message, c.message


class Cover(Mill):
    def checks(self):
        x, y, z = self.slides()
        yield mech.covers_ok(self.pin.tip, self.board.face, by=[x, y, z])
        yield mech.covers_ok(self.pin.tip, (xyz(x=-30 * mm, y=-30 * mm, z=12 * mm), xyz(x=30 * mm, y=30 * mm,
                                                                                  z=12 * mm)),
                          by=[x, y, z], on=self.board, name="corners")


def test_covers_names_the_shortfall_on_each_side():
    c, corners = (c for c in build(type("C", (Cover,), {"reach": 40 * mm})()).checks if c.name.startswith(("cov",
                                                                                                         "corn")))
    assert not c.passed and "short 20mm on -x; short 20mm on +x; short 20mm on -y; short 20mm on +y" in c.message
    assert "pin.tip does not reach all of board.face (120mm x 120mm) over head -40mm to 40mm, table -40mm to 40mm" \
        in c.message and "lengthen the slides' ranges (head, table: Slide range=), or a smaller area" in c.message
    assert corners.passed and "to spare 10mm on -x, 10mm on +x, 10mm on -y, 10mm on +y" in corners.message


def test_covers_passes_with_the_spare_and_leaves_out_a_slide_along_the_normal():
    c = next(c for c in build(type("C", (Cover,), {"reach": 70 * mm, "z_low": -15 * mm})()).checks
             if c.name.startswith("cov"))
    assert c.passed and "to spare 10mm on -x, 10mm on +x, 10mm on -y, 10mm on +y" in c.message, c.message
    assert "pin: no travel across the area" in c.message, c.message


@pytest.mark.parametrize("area, words", [
    ("pin.tip", "covers area is a face port (self.spoilboard.top) or two corners"),
    ("box", "span a box, not a rectangle"),
    (float("nan"), "xyz x: must be a finite length, got nanmm"),  # R1 batch 10 B19: passed ("to spare nanmm")
    (float("inf"), "xyz x: must be a finite length, got infmm"),  # B19: failed uncoded
])
def test_covers_refuses_what_is_not_an_area(area, words):
    class Bad(Mill):
        def checks(self):
            x, y, z = self.slides()
            if area == "box":
                yield mech.covers_ok(self.pin.tip, (xyz(x=-30 * mm, y=-30 * mm, z=0 * mm),
                                                 xyz(x=30 * mm, y=30 * mm, z=6 * mm)), by=[x, y])
            elif isinstance(area, float):
                yield mech.covers_ok(self.pin.tip, (xyz(x=area * mm, y=-30 * mm, z=0 * mm),
                                                 xyz(x=30 * mm, y=30 * mm, z=0 * mm)), by=[x, y])
            else:
                yield mech.covers_ok(self.pin.tip, self.pin.tip, by=[x, y])

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert words in c.message, (c.code, c.message)
    assert c.code == ("invalid-size" if isinstance(area, float) else "bad-check-args"), (c.code, c.message)


@pytest.mark.parametrize("call, words", [
    (lambda s, x, y, z: mech.turns_ok(s, [x, y, z], allow=[(s.pin, s.board, 0 * mm)]),
     "turns allow depth is how far the cutter may enter, over 0"),
    (lambda s, x, y, z: mech.turns_ok(s.head, s.pin, allow=[(s.pin, s.board, 1 * mm)]), "turns allow= is for slides"),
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
                yield mech.turns_ok(self, list(self.slides()), allow=allow(self), name="three")

        c = next(c for c in build(Ok()).checks if c.name == "three")
        assert c.passed and "pin may enter board up to 2mm (allow=)" in c.message, c.message


@pytest.mark.parametrize("depth, passed", [(None, False), (2 * mm, True), (0.5 * mm, False)])
def test_one_slide_takes_allow_too(depth, passed):
    class Plunge(Mill):
        z_low = -15 * mm

        def checks(self):
            z = self.slides()[2]
            yield mech.turns_ok(self, z, allow=None if depth is None else [(self.pin, self.board, depth)], name="z")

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
        yield mech.turns_ok(self, slides, allow=[(self.head.pin, self.y.board, 2 * mm)], name="three")
        yield mech.covers_ok(self.head.tip, self.y.board.face, by=slides, name="covers")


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
            yield mech.covers_ok(self.head.tip, self.y.board.face, by=[self.head.x_travel, self.y.slide], name="covers")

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


# --- batch 5 (T9-I1, Decision 29 overridden): a pair several slides move is swept along each of them in turn, the
# others on their lines and where they are built: the list's order changes nothing, and the box never passes what a
# sweep of some of its slides fails ----------------------------------------------------------------------------------


class Ell(Part):
    """An L bracket, its legs 60 x 3 x 20mm along its -x and -y edges (z 0 to 20), its box 60 x 60 about its origin:
    a footprint the lattice of each axis' lines (x and y at -22, 0, 22) misses."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.leg_x = Box(60 * mm, 3 * mm, 20 * mm).at(0 * mm, -28.5 * mm, 0 * mm)
        self.leg_y = Box(3 * mm, 60 * mm, 20 * mm).at(-28.5 * mm, 0 * mm, 0 * mm)


class EllMill(Mill):
    """The review's probe: the mill with the L on its table for a board, the pin's tip 5mm over it and 10mm down
    into its height at the bottom of z; the head and the pin built at x `pin_x`; `order` the slides' order."""

    z_low = -15 * mm
    pin_x = 0 * mm
    order = "xyz"

    def build(self):
        self.table = Block(size=20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.board = Ell()
        self.head = Block(size=15 * mm).at(self.pin_x, 0 * mm, 60 * mm)
        self.pin = Pin().at(self.pin_x, 0 * mm, 55 * mm)

    def checks(self):
        named = dict(zip("xyz", self.slides()))
        slides = [named[c] for c in self.order]
        yield mech.turns_ok(self, slides if len(slides) > 1 else slides[0], name="three")


@pytest.mark.parametrize("order", ["xyz", "xzy", "yxz", "yzx", "zxy", "zyx"])
def test_the_box_finds_an_l_between_its_lines_in_any_order(order):
    """The L centred under the pin: [x, y, z] and [y, x, z] passed (z swept on the lattice of x's and y's lines, which
    the legs fall between), the other orders failed."""
    c = _check(base=EllMill, order=order)
    assert not c.passed and "m.board and m.pin touch or overlap" in c.message, c.message


@pytest.mark.parametrize("order", ["z", "yz", "zy", "xyz", "yxz", "zyx"])
def test_the_box_never_passes_what_some_of_its_slides_fail(order):
    """The pin built over the L's -x leg (x -28.5): z alone plunges into it, and so do [y, z] and [z, y]; [x, y, z]
    passed, x's lines (17.75 and 40) leaving out where it is built."""
    c = _check(base=EllMill, pin_x=-28.5 * mm, order=order)
    assert not c.passed and "touch or overlap" in c.message and "m.board" in c.message, c.message


def test_the_box_says_what_it_swept():
    """The pass names each slide swept in turn, the others on lines and where they are built, and claims no more."""
    c = _check()
    assert c.passed, c.message
    assert "over head, table and pin: each pair along each of its slides in turn, the others on lines" in c.message, \
        c.message
    assert "so a line crosses it" not in c.message.split("over head, table and pin")[1], c.message


class RideMill(Mill):
    """The head rides on a post (x's rides=) that the pin, carried by x, plunges into along z: a ride is the riding
    slide's, so z alone sweeps the pin into it; the box skipped the pair for every slide."""

    def build(self):
        self.table = Block(size=20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.board = Block(size=6 * mm).at(0 * mm, 50 * mm, 0 * mm)
        self.head = Block(size=15 * mm).at(0 * mm, 0 * mm, 60 * mm)
        self.pin = Pin().at(0 * mm, 0 * mm, 50 * mm)
        self.post = Block(size=8 * mm).at(0 * mm, 0 * mm, 8 * mm)  # under the pin: z at -10mm takes its tip to 10

    def slides(self):
        x, y, z = super().slides()
        return mech.Slide(self.head, along="+x", range=(-40 * mm, 40 * mm), at=0 * mm, carried=[self.pin],
                          rides=[self.post]), y, z

    def checks(self):
        x, y, z = self.slides()
        yield mech.turns_ok(self, z, name="z")
        yield mech.turns_ok(self, [x, y, z], name="three")


def test_the_box_sweeps_a_ride_along_the_slides_it_does_not_ride():
    got = {c.name: c for c in build(RideMill()).checks if c.name in ("z", "three")}
    assert not got["z"].passed and "pin and ride_mill.post touch or overlap" in got["z"].message, got["z"].message
    three = got["three"]
    assert not three.passed and "ride_mill.pin and ride_mill.post touch or overlap" in three.message, three.message
    assert "pin at -10mm" in three.message, three.message


# --- batch 5 (T9 minors): covers' height over the area's plane, its signs, on= a sub-assembly, a line of corners;
# allow= given twice ------------------------------------------------------------------------------------------------


def test_covers_says_when_the_tip_never_gets_down_to_the_area():
    """The mill's z goes 10mm down: the pin's tip stays 4mm to 14mm over the board's face. Final review M11: it
    passed ("passes over all of"), so a Z too short for the spoilboard proved the working area; it fails, naming the
    z range that reaches the plane, and that range passes."""
    c = next(c for c in build(type("C", (Cover,), {"reach": 70 * mm})()).checks if c.name.startswith("cov"))
    assert not c.passed and c.message.startswith("pin.tip does not reach board.face (120mm x 120mm) over "), \
        c.message
    assert "the tip stays 4mm to 14mm above its plane over these slides, never reaching it: short 4mm along its " \
           "normal: lower it, pin's range=(-14*mm, 0*mm) (Slide range=), or the area to the tip" in c.message, c.message
    assert c.measured.value == pytest.approx(4.0), c.measured
    deep = next(c for c in build(type("C", (Cover,), {"reach": 70 * mm, "z_low": -14 * mm})()).checks
                if c.name.startswith("cov"))
    assert deep.passed and "pin.tip reaches all of board.face" in deep.message and "stays" not in deep.message, \
        deep.message


def test_covers_fails_a_tip_off_the_plane_with_no_slide_toward_it():
    """M11: by=[x, y] alone, the tip 14mm over the board: it passed over it; it fails naming the slide to add (the Z),
    and with it, its range lowered, it passes."""
    class Flat(Mill):
        by_z = False

        def checks(self):
            x, y, z = self.slides()
            yield mech.covers_ok(self.pin.tip, self.board.face, by=[x, y, z] if self.by_z else [x, y], name="covers")

    c = _check("covers", base=Flat, reach=70 * mm)
    assert not c.passed and "the tip stays 14mm above its plane and no slide of by= moves it toward the plane: give " \
                            "by= the slide that lowers it (a router's Z: by=[x, y, z]); for a tip a swing lowers (a " \
                            "pen lift), give the area as two xyz corners at the tip's height" in c.message, c.message
    assert _check("covers", base=Flat, reach=70 * mm, by_z=True, z_low=-14 * mm).passed


class Lopsided(Cover):
    """The table's range lopsided, -10mm to 70mm: the board moves under the tip the other way, so the tip reaches 70mm
    to -y over it and 10mm to +y."""

    reach = 70 * mm

    def slides(self):
        x, y, z = super().slides()
        return x, mech.Slide(self.table, along="+y", range=(-10 * mm, 70 * mm), at=0 * mm, carried=[self.board]), z


def test_covers_moves_the_area_the_other_way():
    c = next(c for c in build(Lopsided()).checks if c.name.startswith("cov"))
    assert not c.passed and "short 50mm on +y" in c.message and "-y" not in c.message.split(":")[1], c.message


def test_covers_on_a_sub_assembly_moves_with_its_parts():
    """`on=` the bed sub-assembly, whose slide moves its table and board and not the bed itself: the corners move with
    them (they read as still, short 70mm a side along y)."""
    class OnBed(Machine):
        bed = BedOut

        def checks(self):
            slides = [self.head.x_travel, self.y.travel, self.head.z_travel]  # M11: the tip down to the corners
            yield mech.covers_ok(self.head.tip, (xyz(x=-60 * mm, y=-60 * mm, z=6 * mm), xyz(x=60 * mm, y=60 * mm,
                                                                                     z=6 * mm)),
                              by=slides, on=self.y, name="covers")

    [c] = [c for c in build(OnBed()).checks if c.name == "covers"]
    assert c.passed and "to spare 10mm on -x, 10mm on +x, 10mm on -y, 10mm on +y" in c.message, c.message

    class BasedBed(BedOut):
        def build(self):
            super().build()
            self.base = Block(size=10 * mm).at(0 * mm, 90 * mm, -40 * mm)  # still: the slide does not move it

    [c] = [c for c in build(type("M", (OnBed,), {"bed": BasedBed})()).checks if c.name == "covers"]
    assert c.code == "bad-check-args" and "on=y: y.table's slide moves some of its parts and not others: give on= " \
                                          "the part the corners lie on (one of y's, exported from it)" in c.message, \
        c.message


@pytest.mark.parametrize("corners, words", [
    ((0, 0, 6, 30, 0, 6), "span a line, not a rectangle"),
    ((5, 5, 6, 5, 5, 6), "are one point, not a rectangle"),
])
def test_covers_names_corners_that_are_no_rectangle(corners, words):
    class Bad(Mill):
        def checks(self):
            x, y, z = self.slides()
            a, b = xyz(*(v * mm for v in corners[:3])), xyz(*(v * mm for v in corners[3:]))
            yield mech.covers_ok(self.pin.tip, (a, b), by=[x, y])

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert words in c.message and c.code == "bad-check-args", (c.code, c.message)


@pytest.mark.parametrize("allow, words", [
    (lambda s: [(s.pin, s.board, 2 * mm), (s.pin, s.board, 1 * mm)],
     "turns allow: pin and board are given twice (2mm and 1mm): give each pair once"),
    (lambda s: [(s.pin, s.pin, 2 * mm)], "turns allow: pin is both the cutter and the part it enters"),
])
def test_allow_takes_each_pair_once(allow, words):
    class Bad(Mill):
        def checks(self):
            yield mech.turns_ok(self, list(self.slides()), allow=allow(self))

    [c] = [c for c in build(Bad()).checks if not c.passed]
    assert words in c.message and c.code == "bad-check-args", (c.code, c.message)


def test_covers_plane_axes_are_square_on_a_plane_tilted_two_ways():
    """`_plane_axes` kept a second axis only if its projection was square to the first: a plane tilted about two
    axes kept one, and covers checked one direction. Gram-Schmidt keeps two, square to each other and the normal."""
    import math

    from aicad.kits.mech.kernel.covers_measured import _in_plane

    n = (math.sin(0.3) * math.cos(0.2), math.sin(0.2), math.cos(0.3) * math.cos(0.2))
    axes = _in_plane([("x", (1.0, 0.0, 0.0)), ("y", (0.0, 1.0, 0.0)), ("z", (0.0, 0.0, 1.0))], n)
    assert sorted(name for name, _ in axes) == ["x", "y"]  # the nearest the plane first: y, then x
    (_, u), (_, v) = axes
    dot = lambda a, b: sum(p * q for p, q in zip(a, b))  # noqa: E731
    assert dot(u, v) == pytest.approx(0, abs=1e-12) and dot(u, n) == pytest.approx(0, abs=1e-12)
    assert dot(v, n) == pytest.approx(0, abs=1e-12) and dot(v, v) == pytest.approx(1)


# --- batch 6: two slides take the box's scheme (each along the other's lines and where it is built), so the list's
# order changes nothing and no sweep of one of them finds what the two pass; an also= pair is swept along every slide
# that moves it; a box takes square slides ----------------------------------------------------------------------------


@pytest.mark.parametrize("order", ["xz", "zx"])
def test_two_slides_never_pass_what_one_of_them_fails(order):
    """The pin built over the L's -x leg: z alone plunges into it; [x, z] passed (z on x's lines alone, 17.75 and
    40, leaving out where x is built)."""
    c = _check(base=EllMill, pin_x=-28.5 * mm, order=order)
    assert not c.passed and "touch or overlap" in c.message and {"m.board", "m.pin"} <= set(c.message.split()), \
        c.message


@pytest.mark.parametrize("order", ["yz", "zy"])
def test_two_slides_find_the_l_in_either_order(order):
    """The L centred under the pin: [y, z] passed (z on y's lines at -22, 0 and 22, the legs between them) while
    [z, y] failed (y along z's lines)."""
    c = _check(base=EllMill, order=order)
    assert not c.passed and "touch or overlap" in c.message and {"m.board", "m.pin"} <= set(c.message.split()), \
        c.message


class TwoRideMill(RideMill):
    order = "xz"

    def checks(self):
        named = dict(zip("xyz", self.slides()))
        yield mech.turns_ok(self, [named[c] for c in self.order], name="two")


@pytest.mark.parametrize("order", ["xz", "zx"])
def test_two_slides_sweep_a_ride_along_the_other(order):
    """The pin, carried by x, plunged by z into the post x rides on: two slides left the pair out wholesale."""
    c = _check("two", base=TwoRideMill, order=order)
    assert not c.passed and "m.pin and m.post touch or overlap" in c.message, c.message
    assert "pin at -10mm" in c.message, c.message


class Fins(Part):
    """Two 1mm fins 25mm high at x 27 and 43 on a 30 x 20 x 5mm base (x 20 to 50) that the pin never reaches: the
    pair's box puts x's lines at 23, 35 and 47, between the fins."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.base = Box(30 * mm, 20 * mm, 5 * mm).at(35 * mm, 0 * mm, 0 * mm)
        self.fin_a = Box(1 * mm, 20 * mm, 25 * mm).at(27 * mm, 0 * mm, 5 * mm)
        self.fin_b = Box(1 * mm, 20 * mm, 25 * mm).at(43 * mm, 0 * mm, 5 * mm)


class FinMill(Mill):
    """The B5 review's probe: x rides on the fins, the pin (x's, plunged by z) is asked against them with also=, as
    a carried carriage passing a rail is; x alone meets the first fin at 23.53mm."""

    reach = 60 * mm
    order = "xz"
    fenced = True

    def build(self):
        self.table = Block(size=20 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.board = Block(size=6 * mm).at(0 * mm, -50 * mm, 0 * mm)
        self.head = Block(size=15 * mm).at(0 * mm, 0 * mm, 60 * mm)
        self.pin = Pin().at(0 * mm, 0 * mm, 50 * mm)
        self.fins = Fins()

    def slides(self):
        x, y, z = super().slides()
        return mech.Slide(self.head, along="+x", range=(-60 * mm, 60 * mm), at=0 * mm, carried=[self.pin],
                          rides=[self.fins]), y, z

    def checks(self):
        named = dict(zip("xyz", self.slides()))
        slides = [named[c] for c in self.order]
        yield mech.turns_ok(self, slides if len(slides) > 1 else slides[0],
                         also=[(self.pin, self.fins)] if self.fenced else None, name="fins")


@pytest.mark.parametrize("order", ["x", "xz", "zx", "xyz", "zyx", "yzx"])
def test_an_also_pair_that_rides_is_swept_along_every_slide_that_moves_it(order):
    """B5-I1: also=[(pin, fins)] kept the ride's skip in a box of three (passing what x alone fails, in every order),
    and [x, z] swept z alone, on x's lines between the fins. Without also= the ride is honoured: each passes."""
    c = _check("fins", base=FinMill, order=order)
    assert not c.passed and "m.pin and m.fins touch or overlap" in c.message, c.message
    assert _check("fins", base=FinMill, order=order, fenced=False).passed


class HighTower(Tower):
    """The tower over the head's top: met by nothing, in the two slides' class."""

    def build(self):
        Mill.build(self)
        self.tower = Block(size=10 * mm).at(30 * mm, 30 * mm, 90 * mm)


def test_two_slides_say_what_they_swept():
    """Each of the two along the other's lines and where it is built: the rectangle both ways, claiming no more."""
    c = _check("two", base=HighTower)
    assert c.passed, c.message
    assert "over the rectangle: each pair on its own lines of table's range across head: 17 lines for 6 pairs, and " \
           "of head's range across table: 17 lines for 6 pairs, spaced under the pair's combined width across each " \
           "over the band where their boxes meet, and where each is built (not swept between them)" in c.message, \
        c.message
    assert "so a line crosses it" not in c.message, c.message


class Slanted(Mill):
    """z along (0.7, 0, 1): not square to x."""

    listed = "xyz"

    def slides(self):
        x, y, _ = super().slides()
        return x, y, mech.Slide(self.pin, along=(0.7, 0.0, 1.0), range=(-10 * mm, 0 * mm), at=0 * mm)

    def checks(self):
        named = dict(zip("xyz", self.slides()))
        yield mech.turns_ok(self, [named[c] for c in self.listed], name="slant")


@pytest.mark.parametrize("listed", ["xyz", "xz"])
def test_a_box_of_slides_not_square_is_refused(listed):
    """B5 minor: the box reads each pair's lines across each slide as built, which holds for slides square to each
    other; a slanted one is refused, named."""
    c = _check("slant", base=Slanted, listed=listed)
    assert not c.passed and c.code == "bad-check-args", (c.code, c.message)
    assert "head's and pin's slides are not square to each other" in c.message, c.message
    assert _check("slant", base=Slanted, listed="xy").passed


# --- batch 7: turns([one slide]); covers counts each axis once and says when the tip stays under the area; an allowed
# pair's closest reading labelled; a skewed box names how far off square ----------------------------------------------


def test_a_list_of_one_slide_is_that_slide():
    """m1: turns(self, [x]) was refused ("turns takes a list of Slides ... got [Slide(...)]"): it sweeps x, as
    turns(self, x) does."""
    class One(Mill):
        def checks(self):
            x = self.slides()[0]
            yield mech.turns_ok(self, [x], name="listed")
            yield mech.turns_ok(self, x, name="alone")

    got = {c.name: c for c in build(One()).checks if c.name in ("listed", "alone")}
    assert got["listed"].passed and got["listed"].message == got["alone"].message, got["listed"].message


class Twice(Mill):
    """by= with x given twice, or a second slide moving the head along x (a dual-drive gantry's other screw), or a
    fine stage on the pin, ±10mm along x on the head (it carries the pin): stacked, it adds reach."""

    by = "twice"

    def checks(self):
        x, y, z = self.slides()
        x2 = mech.Slide(self.head, along="+x", range=(-40 * mm, 40 * mm), at=0 * mm, carried=[self.pin])
        fine = mech.Slide(self.pin, along="+x", range=(-10 * mm, 10 * mm), at=0 * mm)
        by = {"twice": [x, x, y], "parallel": [x, x2, y], "stacked": [x, fine, y]}[self.by]
        yield mech.covers_ok(self.pin.tip, self.board.face, by=by, name="covers")


@pytest.mark.parametrize("by, words", [
    ("twice", "covers by: head is given twice: give each axis once; for a dual-drive gantry, the one slide that "
              "carries it"),
    ("parallel", "covers by: head and head move pin along the same line, neither carrying the other: give each axis "
                 "once; for a dual-drive gantry, the one slide that carries it"),
])
def test_covers_counts_each_axis_once(by, words):
    """I9: by=[x, x, y] passed "to spare 20mm" on every side where by=[x, y] is short 20mm (each slide's range added
    to the reach); two parallel slides of one carriage the same."""
    [c] = [c for c in build(type("T", (Twice,), {"by": by})()).checks if not c.passed]
    assert c.status == "fail" and c.code == "bad-check-args" and words in c.message, (c.code, c.message)


def test_covers_adds_a_stacked_stage():
    """A fine stage on the coarse one's carriage (the coarse slide carries the fine one's part) adds its reach."""
    c = _check("covers", base=Twice, by="stacked")
    assert not c.passed and "short 10mm on -x; short 10mm on +x; short 20mm on -y; short 20mm on +y" in c.message, \
        c.message


def test_covers_says_when_the_tip_stays_under_the_area():
    """m16: a tip under the area's plane read "passes over ... never reaching it: raise it"."""
    class Under(Mill):
        def checks(self):
            x, y, z = self.slides()
            yield mech.covers_ok(self.pin.tip, (xyz(x=-30 * mm, y=-30 * mm, z=30 * mm), xyz(x=30 * mm, y=30 * mm,
                                                                                       z=30 * mm)),
                              by=[x, y, z], on=self.board, name="covers")

    c = _check("covers", base=Under, reach=70 * mm)
    assert not c.passed and "passes" not in c.message, c.message  # final review M11: it passed under all of it
    assert "the tip stays 10mm to 20mm under its plane (into the area) over these slides, never reaching it: short " \
           "10mm along its normal: raise it, pin's range=(-10*mm, 10*mm) (Slide range=), or the area to the tip" in \
        c.message, c.message

    class Raised(Under):
        def slides(self):
            x, y, _ = Mill.slides(self)
            return x, y, mech.Slide(self.pin, along="+z", range=(-10 * mm, 10 * mm), at=0 * mm)

    assert _check("covers", base=Raised, reach=70 * mm).passed


def test_an_allowed_pairs_closest_reading_says_how_deep_it_enters():
    """T11 (a): the closest reading of an allowed pair is its margin to the allowed depth: "closest m.board and m.pin,
    1mm" read as 1mm of clearance while the pin is 1mm into the board."""
    c = _check(z_low=-15 * mm, allow=2 * mm)
    assert c.passed and "closest m.board and m.pin: pin enters board 1mm of its 2mm allowed, at head at -40mm" in \
        c.message, c.message
    assert "closest m.board and m.pin, 1mm" not in c.message, c.message


def test_a_box_slightly_off_square_says_how_far():
    """B6 nit: a slide 0.0057deg off square read "(90deg apart)" in a refusal saying the slides are not square."""
    class Skew(Slanted):
        def slides(self):
            x, y, _ = Mill.slides(self)
            return x, y, mech.Slide(self.pin, along=(1e-4, 0.0, 1.0), range=(-10 * mm, 0 * mm), at=0 * mm)

    c = _check("slant", base=Skew, listed="xz")
    assert not c.passed and c.code == "bad-check-args", (c.code, c.message)
    assert "(0.00573deg off square)" in c.message and "90deg apart" not in c.message, c.message


class Rail(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(400 * mm, 12 * mm, 8 * mm)


class OneRail(Assembly):
    """B6 (a): two carriages on one rail, their slides along the same line, each 20mm long, 100mm apart as built:
    they meet only when a's position and b's (b runs along -x) sum to 80mm, which neither alone reaches (a moves
    `reach` at most, b 60mm less) but the two together do when `reach` is over 70. A z head over both (a square third
    slide)."""

    reach = 60 * mm
    three = False

    def build(self):
        self.rail = Rail()
        self.c1 = Block(size=20 * mm).at(-50 * mm, 0 * mm, 8 * mm)
        self.c2 = Block(size=20 * mm).at(50 * mm, 0 * mm, 8 * mm)
        self.head = Block(size=10 * mm).at(0 * mm, 0 * mm, 60 * mm)

    def slides(self):
        r = self.reach
        a = mech.Slide(self.c1, along="+x", range=(-60 * mm, r), at=0 * mm, rides=[self.rail])
        b = mech.Slide(self.c2, along="-x", range=(-60 * mm, r - 60 * mm), at=0 * mm, rides=[self.rail])
        z = mech.Slide(self.head, along="+z", range=(-20 * mm, 0 * mm), at=0 * mm)
        return a, b, z

    def checks(self):
        a, b, z = self.slides()
        yield mech.turns_ok(self, [a, b, z] if self.three else [a, b], name="both")
        yield mech.turns_ok(self, a, name="a")
        yield mech.turns_ok(self, b, name="b")


@pytest.mark.parametrize("three", [False, True])
def test_two_carriages_on_one_rail_are_swept_along_their_relative_travel(three):
    """B6 (a): a box refused two slides along one line (G2b's rectangle had passed them unsoundly): each pair is
    swept along the travel it has relative to the other (their ranges' sum), so the carriages that meet only when
    both move fail, where neither slide alone does. b runs along -x: its range counts the other way."""
    got = {c.name: c for c in build(type("R", (OneRail,), {"reach": 75 * mm, "three": three})()).checks}
    assert got["a"].passed and got["b"].passed, (got["a"].message, got["b"].message)
    both = got["both"]
    assert not both.passed and "r.c1 and r.c2 touch or overlap" in both.message, both.message
    pa = float(both.message.split("c1 at ", 1)[1].split("mm", 1)[0])
    pb = float(both.message.split("c2 at ", 1)[1].split("mm", 1)[0])
    assert pa + pb == pytest.approx(80, abs=0.15), both.message  # c1's right face meets c2's left
    ok = {c.name: c for c in build(type("R", (OneRail,), {"reach": 60 * mm, "three": three})()).checks}["both"]
    assert ok.passed and "c1 and c2 slide along one line: swept along their relative travel" in ok.message, \
        ok.message
    # B6 (b): a pair that never meets says how near its boxes come (a lower bound on its distance), in a square box too
    square = _check()
    assert "2 pairs never meet across head, table and pin (their boxes; the nearest, board and pin, stay at least " \
           "4mm apart)" in square.message, square.message  # the pin's tip 14mm over the board, z going 10mm down
    assert "1 pair never meets across c1 and c2 (their boxes; the nearest, c1 and c2, stay at least 20mm apart)" in \
        ok.message, ok.message


class Arm(Assembly):
    """An arm swinging about a pivot, a slider on it sliding along it (+x as built)."""

    def build(self):
        self.pivot = Pin()
        self.slider = Block().at(40 * mm, 0 * mm, 0 * mm)


class Swinger(Assembly):
    def build(self):
        self.arm = Arm()


def test_combine_moves_a_slide_inside_a_swinging_arm_along_the_arm():
    """B6 (d): combine applied a turning sub-assembly's turn before a unit's own shift, so the slider moved along its
    slide as built, not along the arm as turned: its own shift first, then the arm's turn (level by level); with no
    turn above it, its shifts still sum with its sub-assembly's as before."""
    from aicad.checks import Composed, Moved, Rotate, Shift, combine

    s = Swinger().record()
    turn = Moved("arm at 30deg", ((s.arm, Rotate(s.arm.pivot.tip, 30.0)),))
    slide = Moved("slider at 10mm", ((s.arm.slider, Shift((10.0, 0.0, 0.0))),))
    for order in ((turn, slide), (slide, turn)):
        moves = dict((u.name, m) for u, m in combine(list(order)).moves)
        assert moves["slider"] == Composed((Shift((10.0, 0.0, 0.0)), Rotate(s.arm.pivot.tip, 30.0))), moves
    lift = Moved("arm at 5mm", ((s.arm, Shift((0.0, 0.0, 5.0))),))
    assert dict((u.name, m) for u, m in combine([lift, slide]).moves)["slider"] == Shift((10.0, 0.0, 5.0))


# --- R1 final review (batch 8) M7: a slide given twice, and a dual-drive gantry's two slides, are one axis ---------


class Gantry(Mill):
    """The table driven by two screws: y1 over +/-40mm, y2 (the same table and board, along one line, neither
    carrying the other) over -40 to 20mm, given `y2_along` ("-y": the same travel counted the other way), and a stop
    off the board's +y edge that the board meets past y 25mm: y1 alone reaches it, the two together do not."""

    y2_along = "+y"
    listed = "y1 y2"
    stop_y = 90 * mm  # the stop's -y face 5mm short of it; the board's +y edge at 60mm + y

    def build(self):
        super().build()
        self.stop = Block(size=10 * mm).at(0 * mm, self.stop_y, 0 * mm)

    def checks(self):
        x, y1, z = self.slides()
        span = (-40 * mm, 20 * mm) if self.y2_along == "+y" else (-20 * mm, 40 * mm)
        y2 = mech.Slide(self.table, along=self.y2_along, range=span, at=0 * mm, carried=[self.board])
        named = {"x": x, "y1": y1, "y2": y2, "z": z}
        yield mech.turns_ok(self, [named[k] for k in self.listed.split()], name="gantry")
        yield mech.turns_ok(self, y1, name="y1")
        yield mech.turns_ok(self, x, name="x")
        yield mech.turns_ok(self, [x, x], name="x twice")


@pytest.mark.parametrize("listed", ["y1 y2", "y2 y1", "x y1 y2", "x y1 y2 z", "y1 x y2"])
@pytest.mark.parametrize("y2_along", ["+y", "-y"])
def test_a_dual_drive_gantry_is_one_axis_over_both_ranges(listed, y2_along):
    """Final review M7: batch 7 swept two parallel slides of one part over the sum of their ranges ("head at 40mm,
    head at 7.5mm", 47.5mm on a +/-40mm slide), failing a dual gantry at 60mm with "shorten the stroke". They move
    the table together: one axis, over the positions both reach (-40 to 20mm), so the stop past 25mm is never met."""
    got = {c.name: c for c in build(type("G", (Gantry,), {"listed": listed, "y2_along": y2_along})()).checks}
    assert not got["y1"].passed and "g.board and g.stop touch or overlap" in got["y1"].message, got["y1"].message
    c = got["gantry"]
    assert c.passed and c.code is None, c.message
    assert "table together" in c.message and "table at 60mm" not in c.message, c.message


def test_a_dual_drive_gantry_still_meets_what_both_reach():
    """The stop moved inside the shared range: the two together meet it, at y 15mm or more (and 20mm at most)."""
    c = {c.name: c for c in build(type("G", (Gantry,), {"stop_y": 80 * mm})()).checks}["gantry"]
    assert not c.passed and "board and" in c.message and "stop touch or overlap" in c.message, c.message
    at = float(c.message.split("table at ", 1)[1].split("mm", 1)[0])
    assert 15 - 0.15 <= at <= 20, c.message


def test_a_slide_given_twice_is_swept_once():
    """M7: turns(self, [x, x]) failed at "head at 40mm, head at 7.5mm" where turns(self, x) passes."""
    got = {c.name: c for c in build(Gantry()).checks}
    assert got["x twice"].passed and got["x twice"].message == got["x"].message, got["x twice"].message


def test_a_stacked_fine_stage_still_adds_its_reach():
    """M7: a fine stage on the coarse one's carriage (x carries the pin, the fine stage's part) is no dual drive:
    the two add, so the pin meets a wall the coarse slide alone never reaches."""
    class Fine(Mill):
        def build(self):
            super().build()
            self.wall = Block(size=10 * mm).at(57 * mm, 0 * mm, 30 * mm)  # x 52 to 62; the pin's edge at 43 + x

        def checks(self):
            x, y, z = self.slides()
            fine = mech.Slide(self.pin, along="+x", range=(-10 * mm, 10 * mm), at=0 * mm)
            yield mech.turns_ok(self, [x, fine], name="stacked")
            yield mech.turns_ok(self, x, name="coarse")

    got = {c.name: c for c in build(Fine()).checks}
    assert got["coarse"].passed, got["coarse"].message
    assert not got["stacked"].passed and "pin and" in got["stacked"].message, got["stacked"].message


class Shuttle(Assembly):
    """A unit that moves all of itself along its own +y (its travel exported), turned 90deg in the machine: its +y
    the machine's -x."""

    def build(self):
        self.beam = Block(size=10 * mm)
        self.pad = Block(size=6 * mm).at(0 * mm, 0 * mm, 10 * mm)
        self.port("travel", mech.Slide(self.beam, along="+y", range=(-30 * mm, 30 * mm), at=0 * mm,
                                       carried=[self.pad]))


class TwoFrames(Assembly):
    """The shuttle driven twice along one line: from the machine (along -x) and by its own exported travel (its +y,
    the machine's -x), declared in two assemblies' axes. A stop 50mm off: one axis (30mm) never meets it, the two
    ranges summed (60mm) do. `one` gives the fix: the machine's slide alone."""

    one = False

    def build(self):
        self.unit = Shuttle().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)
        self.stop = Block(size=10 * mm).at(-50 * mm, 0 * mm, 0 * mm)  # its +x face at -45; the beam's -x at -5 - x

    def checks(self):
        drive = mech.Slide(self.unit, along="-x", range=(-30 * mm, 30 * mm), at=0 * mm)
        yield mech.turns_ok(self, [drive] if self.one else [drive, self.unit.travel], name="gantry")


def test_two_parallel_slides_of_one_part_in_two_assemblies_axes_are_refused_not_summed():
    """Final review (batch 8 minor): turns merges two parallel slides moving one part only when both are in one
    assembly's axes; from two (the machine's and the unit's own exported travel) they were swept as two axes, the
    ranges summed, so the shuttle met a stop at 50mm that 30mm of travel never reaches. The kernel reads their world
    directions: along one line, moving one part, neither carrying the other, they are refused with covers' ONCE fix,
    and that fix passes."""
    from aicad.mechanism.moving import ONCE

    c = next(c for c in build(TwoFrames()).checks if c.name == "gantry")
    assert c.code == "bad-check-args" and ONCE in c.message, c.message
    assert ("turns: unit and unit.beam move unit.beam along the same line, neither carrying the other, declared in two "
            "assemblies' axes") in c.message, c.message
    fixed = next(c for c in build(type("T", (TwoFrames,), {"one": True})()).checks if c.name == "gantry")
    assert fixed.passed, fixed.message


# --- R1 final review (batch 8) M8: combine's nested motion is the deepest moved sub-assembly's, in any list order ---


class Carriage(Assembly):
    def build(self):
        self.slider = Block()


class Bridge(Assembly):
    def build(self):
        self.head = Carriage()


class Holder(Assembly):
    def build(self):
        self.arm = Arm()


class Nested(Assembly):
    """Nested sub-assemblies whose own motions combine: g > head > slider (no motion of its own), and h > arm >
    slider, the arm swinging inside h."""

    def build(self):
        self.g = Bridge()
        self.h = Holder()


def _at(moves, key, point=(0.0, 0.0, 0.0)) -> tuple:
    from OCP.gp import gp_Pnt

    p = gp_Pnt(*point).Transformed(moves[key])
    return round(p.X(), 6) + 0.0, round(p.Y(), 6) + 0.0, round(p.Z(), 6) + 0.0


def test_combine_moves_a_nested_unit_by_its_deepest_moved_sub_assembly_in_any_order():
    """M8: a unit with no motion of its own inherited the first moved sub-assembly listed above it, not the deepest
    (which `combine` already folds its ancestors into): combine([x, y]) moved the slider (50, 100, 0), combine([y, x])
    (0, 100, 0); with an arm swinging inside h, [turn, lift] and [lift, turn] put it in two places."""
    from aicad.checks import Moved, Rotate, Shift, combine
    from aicad.kernel.evaluate import evaluate
    from aicad.kernel.measure import _step_moves

    class Decl:
        label, source = "test", None

    s = Nested().record()
    node = evaluate(s)
    x = Moved("head at 50mm", ((s.g.head, Shift((50.0, 0.0, 0.0))),))
    y = Moved("g at 100mm", ((s.g, Shift((0.0, 100.0, 0.0))),))
    got = {order: _at(_step_moves(node, Decl, combine(list(order)).moves), "g.head.slider") for order in ((x, y), (y, x))}
    assert got[(x, y)] == got[(y, x)] == (50.0, 100.0, 0.0), got
    turn = Moved("arm at 90deg", ((s.h.arm, Rotate(s.h.arm.pivot.tip, 90.0)),))
    lift = Moved("h at 60mm", ((s.h, Shift((0.0, 60.0, 0.0))),))
    one, two = (_at(_step_moves(node, Decl, combine(list(order)).moves), "h.arm.slider", (40.0, 0.0, 0.0))
                for order in ((turn, lift), (lift, turn)))
    assert one == two and one[1] != 0.0 and abs(one[0]) < 1e-6, (one, two)  # turned off +x, then lifted


def test_covers_refuses_a_slide_across_the_area_off_its_axes():
    """Final review carry-over 7: covers read the reach as a rectangle along the checking assembly's axes, so one
    diagonal slide "reached all of" 80 x 80 (its line read as the square it spans). A slide moving the tip across
    the area off those axes is refused, as turns refuses a box not square, naming how far off and the fix."""
    class Diagonal(Mill):
        def checks(self):
            x, y, z = self.slides()
            diag = mech.Slide(self.head, along=(1.0, 1.0, 0.0), range=(-60 * mm, 60 * mm), at=0 * mm,
                              carried=[self.pin])
            area = (xyz(x=-40 * mm, y=-40 * mm, z=12 * mm), xyz(x=40 * mm, y=40 * mm, z=12 * mm))
            yield mech.covers_ok(self.pin.tip, area, by=[diag, z], name="covers")

    c = _check("covers", base=Diagonal)
    assert not c.passed and c.code == "bad-check-args", (c.code, c.message)
    assert "covers by: head moves the tip across the area 45deg off x" in c.message, c.message
    assert "give by= slides along x and y (Slide along=)" in c.message, c.message


# --- R1 final review (batch 8) carry-over 9: stacked slides along one line, a pair riding on one of them ------------


class StopRail(Part):
    """A rail along x (z 0 to 8), its end stop at `stop_x` (10mm along x, 40mm across, 20mm tall)."""

    process = "cnc"
    material = "aluminium_6061"
    stop_x: Length = 195 * mm

    def build(self):
        self.body = Box(700 * mm, 12 * mm, 8 * mm)
        self.stop = Box(10 * mm, 40 * mm, 20 * mm).at(self.stop_x, 0 * mm, 0 * mm)


class FineRail(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 12 * mm, 4 * mm)


class Hook(Part):
    """A fine carriage on the fine rail (z 32 to 42, out to y 16), a finger hanging beside the coarse carriage and the
    rail to z 5 (x -2 to 2, y 12 to 16): the rail's end stop is in its way."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 22 * mm, 10 * mm).at(0 * mm, 5 * mm, 32 * mm)
        self.finger = Box(4 * mm, 4 * mm, 37 * mm).at(0 * mm, 14 * mm, 5 * mm)


class Stacked(Assembly):
    """A coarse carriage on the rail (a: up to 150mm, riding on it) carrying a fine rail and the hook, which a fine
    slide moves along it (b: up to 100mm, riding on the fine rail), both along x: the hook's finger (x -52 to -48)
    meets the end stop (its -x face at 190mm) when a and b together move it 238mm, which neither does alone."""

    stop_x = 195 * mm

    def build(self):
        self.rail = StopRail(stop_x=self.stop_x)
        self.coarse = Block(size=20 * mm).at(-50 * mm, 0 * mm, 8 * mm)
        self.fine_rail = FineRail().at(-50 * mm, 0 * mm, 28 * mm)
        self.hook = Hook().at(-50 * mm, 0 * mm, 0 * mm)

    def checks(self):
        a = mech.Slide(self.coarse, along="+x", range=(-10 * mm, 150 * mm), at=0 * mm,
                       carried=[self.fine_rail, self.hook], rides=[self.rail])
        b = mech.Slide(self.hook, along="+x", range=(-10 * mm, 100 * mm), at=0 * mm, rides=[self.fine_rail])
        yield mech.turns_ok(self, [a, b], name="both")


def test_stacked_slides_along_one_line_with_a_ride_are_swept_together():
    """Carry-over 9: a box refused two slides along one line when a pair rode on one of them, naming "sweep each of
    those slides on its own", which misses the two moving together. The ridden slide is held on lines of its travel
    and the other swept along each: the hook meets the stop with a and b at 238mm together; 300mm off, it passes."""
    both = {c.name: c for c in build(Stacked()).checks}["both"]
    assert not both.passed and both.code is None and "stacked.hook and stacked.rail touch or overlap" in both.message, \
        both.message
    pa = float(both.message.split("coarse at ", 1)[1].split("mm", 1)[0])
    pb = float(both.message.split("hook at ", 1)[1].split("mm", 1)[0])
    assert pa + pb == pytest.approx(238, abs=0.15), both.message
    far = {c.name: c for c in build(type("S", (Stacked,), {"stop_x": 300 * mm})()).checks}["both"]
    assert far.passed, far.message
