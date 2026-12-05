"""`mech.fits_ok` reads relations (W1, relations spec §5.3, #40): a journal in its `BearingShell`s (the mech kit's
found `turns` relation, `fit="bearing"`) is left to the bearing, not judged as a fit; a relation's stated class pair
(`relate(pin, bush, "press", fit="H7/p6")`) judges the rounds it covers with no `Part.fit` mark, and a mark that
disagrees with it fails naming both."""
from aicad import Assembly, Cylinder, Holes, Part, build, deg, mm, relate
from aicad.kits import mech

SHELL = mech.BearingShellSpec(30 * mm, 12 * mm, 2 * mm)


class Journal(Part):
    """A Ø30 journal 25mm long, its class f7 declared."""

    process = "turn"
    material = "steel"

    def build(self):
        self.body = Cylinder(15 * mm, 25 * mm)
        self.fit(self.body, "f7")


class Bush(Part):
    """A Ø20 bush, a Ø6 bore through it (its class `bore_fit`, None: none)."""

    process = "cnc"
    material = "steel"
    bore_fit = None

    def build(self):
        self.body = Cylinder(10 * mm, 10 * mm)
        self.bore = Holes(6 * mm).through(self.body.top)
        if self.bore_fit:
            self.fit(self.bore, self.bore_fit)


class MarkedBush(Bush):
    bore_fit = "H8"


class Pin(Part):
    """A Ø6 pin 20mm long, through the bush."""

    process = "cnc"
    material = "steel"

    def build(self):
        self.body = Cylinder(3 * mm, 20 * mm).at(0 * mm, 0 * mm, -5 * mm)


def fits_of(assembly):
    [c] = [c for c in build(assembly).checks if c.name == "fits_ok"]
    return c


def test_a_journal_in_its_bearing_shells_is_left_to_the_bearing():
    class Main(Assembly):
        def build(self):
            self.upper = mech.BearingShell(SHELL).at(0 * mm, 0 * mm, 0 * mm)
            self.lower = mech.BearingShell(SHELL).at(0 * mm, 0 * mm, 0 * mm, turn=180 * deg)
            self.journal = Journal().at(0 * mm, 0 * mm, -5 * mm)
            self.allow("parts-overlap", reason="a journal in its shells")

        def checks(self):
            yield mech.fits_ok(self)

    c = fits_of(Main())
    assert c.passed, c.message
    assert "2 pairs in plain bearing shells left to mech.PlainBearing" in c.message, c.message


def test_a_press_relation_judges_its_rounds_by_its_fit():
    class Pressed(Assembly):
        fit = "H7/p6"

        def build(self):
            self.bush = Bush()
            self.pin = Pin()
            relate(self.pin, self.bush, "press", fit=self.fit)
            self.allow("parts-overlap", reason="pressed")

        def checks(self):
            yield mech.fits_ok(self)

    c = fits_of(Pressed())
    assert c.passed, c.message
    assert "pin.body ⌀6 p6 (+0.02/+0.012) in bush.bore H7 (+0.012/0): an interference fit" in \
        c.message and "the press relation's fit H7/p6" in c.message, c.message

    class Loose(Pressed):
        fit = "H7/g6"

    c = fits_of(Loose())
    assert not c.passed and "a clearance fit" in c.message and "not transition or interference" in c.message, \
        c.message


def test_a_mark_disagreeing_with_the_relation_names_both():
    class Marked(Assembly):
        def build(self):
            self.bush = MarkedBush()
            self.pin = Pin()
            relate(self.pin, self.bush, "press", fit="H7/p6")
            self.allow("parts-overlap", reason="pressed")

        def checks(self):
            yield mech.fits_ok(self)

    c = fits_of(Marked())
    assert not c.passed
    assert "the press relation's fit H7/p6" in c.message and "bush.bore is marked H8" in c.message, c.message
