"""Rated feet and feet_ok (R1 spec §2): Sorbothane's hemispheres, Newport's and RS PRO's mounts with their load
windows; the machine's weight shared by equal-stiffness feet under it, rigid; over a window fails, under it warns
`foot-load`, an unrated foot (a Bumpon) is refused naming rated ones, feet in a line tip."""
import pytest

from aicad import Assembly, Box, Length, N, Part, Pose, Sim, Surroundings, build, kg, mm
from aicad.kits.structure import feet_ok
from aicad.parts import Foot
from aicad.parts import foot_data as fd


def test_the_rated_feet():
    s = fd.foot("SORBOTHANE_150_70")
    assert s.d.value == pytest.approx(38.1) and s.h.value == pytest.approx(19.05)
    assert s.load_min.to(kg) == pytest.approx(14 * 0.4536) and s.load_max.to(kg) == pytest.approx(30 * 0.4536)
    assert s.load_max.source is fd.SORBOTHANE and s.window().startswith("6.35kg to 13.6kg per foot (Sorbothane")
    n = fd.foot("Newport M-SA2-FT-70")
    assert n is fd.NEWPORT_M_SA2_FT_70 and n.screw.name == "M6" and n.load_min.to(kg) == pytest.approx(8)
    assert fd.RS_PRO_1264314.load_min is None and fd.RS_PRO_1264314.window().startswith("up to 54.6kg per foot")
    assert fd.foot("SJ5003").window().startswith("no load rating")


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.slab = Box(400 * mm, 300 * mm, 12 * mm)


class Weight(Part):
    process = "none"
    material = "steel"
    h: Length = 40 * mm

    def build(self):
        self.body = Box(100 * mm, 100 * mm, self.h)


class Machine(Assembly):
    """A 400 x 300 plate on feet at (+/-180, +/-130), a steel block `h` tall on it at x = `off`."""

    foot = "SORBOTHANE_150_50"
    off: Length = 0 * mm
    h: Length = 154 * mm
    n = 4

    def build(self):
        self.base = Base()
        self.weight = Weight(h=self.h).at(self.off, 0 * mm, 12 * mm)
        points = [(-180, -130), (180, -130), (180, 130), (-180, 130)] if self.n == 4 else [(-180, 0), (180, 0)]
        self.feet = Foot(self.foot).at_each([Pose(x * mm, y * mm, 0 * mm) for x, y in points])

    def checks(self):
        yield feet_ok(self)


def _feet(base=None, **attrs):
    params = {k: attrs.pop(k) for k in ("off", "h") if k in attrs}  # Length params: given, not class attributes
    return next(c for c in build(type("M", (base or Machine,), attrs)(**params)).checks if c.name == "feet_ok")


def test_within_the_window():
    c = _feet()
    assert c.passed and c.warns is None, c.message
    assert c.message.startswith("16.1kg on 4 feet, its centre of mass at (0.0, 0.0)mm: 4.02kg to 4.02kg per foot")
    assert "within SORBOTHANE_150_50's 3.18kg to 6.35kg per foot" in c.message


def test_an_offset_centre_of_mass_loads_the_near_feet():
    """W/n + the offset shared by each foot's lever: 16.1kg, 90.3mm off along x: 2.0kg and 6.03kg."""
    c = _feet(off=120 * mm)
    assert c.warns == "foot-load", c.message
    assert "2kg to 6.03kg per foot" in c.message and "feet[0] 2kg, feet[3] 2kg under SORBOTHANE_150_50's" in \
        c.message, c.message


def test_over_the_window_fails():
    c = _feet(h=300 * mm)
    assert not c.passed and "over SORBOTHANE_150_50's 3.18kg to 6.35kg per foot" in c.message, c.message
    assert c.message.endswith("a foot rated higher, or more feet")


def test_under_the_window_warns():
    c = _feet(foot="SORBOTHANE_150_70")
    assert c.passed and c.warns == "foot-load" and "it isolates poorly" in c.message, c.message


def test_an_unrated_foot_is_refused_naming_rated_ones():
    c = _feet(foot="SJ5023")
    assert not c.passed and c.code == "bad-check-args"
    assert "SJ5023 has no load rating (3M publishes no load rating for a Bumpon)" in c.message
    assert 'Foot("SORBOTHANE_150_70")' in c.message and 'Foot("NEWPORT_M_SA2_FT_70")' in c.message


def test_feet_in_a_line_tip():
    c = _feet(n=2)
    assert not c.passed and "2 feet stand in a line, so the machine tips" in c.message, c.message


# --- batch 7 (Task 10 review minors): a share below zero inside the feet rocks, outside tips; only the feet on the
# plane the machine stands on carry it; the specs' windows read once; feet in their numbers' order -------------------


CORNERS = [(-180, -130), (180, -130), (180, 130), (-180, 130)]


class Corner(Machine):
    """A 300mm steel block on the plate's corner at (150, 100): the centre of mass at about (129, 86), inside the feet
    at (+/-180, +/-130), but feet[0]'s share 1/4 - 129/720 - 86/520 is below zero; `away` puts the block off the
    plate at (400, 0), the centre of mass outside the feet."""

    away = False

    def build(self):
        self.base = Base()
        self.weight = Weight(h=300 * mm).at(*((400 * mm, 0 * mm) if self.away else (150 * mm, 100 * mm)), 12 * mm)
        self.feet = Foot(self.foot).at_each([Pose(x * mm, y * mm, 0 * mm) for x, y in CORNERS])


def test_a_share_below_zero_inside_the_feet_rocks_the_machine():
    """It said the centre of mass "lies outside its feet ... (the machine tips)" with it inside them."""
    c = _feet(Corner, foot="SORBOTHANE_200_70")
    assert not c.passed and "lies inside its feet" in c.message and "outside" not in c.message, c.message
    assert "feet[0] would have to pull (a share below zero), so it lifts off and the machine rocks on the others" in \
        c.message and "centre the feet round the centre of mass (their middle is at (0.0, 0.0)mm), or add one " \
                      "under it" in c.message, c.message
    out = _feet(Corner, foot="SORBOTHANE_200_70", away=True)
    assert not out.passed and "lies outside its feet" in out.message and "the machine tips" in out.message, out.message


@pytest.mark.parametrize("base", [Machine, Corner])
def test_a_placed_machine_names_its_centre_in_its_own_axes(base):
    """R1 batch 10 B14: placed in a parent at (1000, 500) and turned, feet_ok named the centre of mass (and the
    feet's middle) in world coordinates ((1000.0, 500.0)mm); it reads as the machine does flat."""
    from aicad import deg

    attrs = {"foot": "SORBOTHANE_200_70"} if base is Corner else {"off": 30 * mm}
    params = {k: attrs.pop(k) for k in ("off",) if k in attrs}
    inner = type("M", (base,), attrs)

    class Parent(Assembly):
        def build(self):
            self.machine = inner(**params).at(1000 * mm, 500 * mm, 0 * mm, turn=90 * deg)

    flat = _feet(base, **dict(attrs, **params))
    placed = next(c for c in build(Parent()).checks if c.name == "feet_ok")
    assert placed.message == flat.message, (placed.message, flat.message)
    assert "1000" not in placed.message and "500.0" not in placed.message, placed.message


def test_only_the_feet_it_stands_on_carry_it():
    """A Bumpon on the block's top (a lid's bumper) is no support: feet_ok refused the machine as unrated."""
    class Bumper(Machine):
        def build(self):
            super().build()
            self.bumper = Foot("SJ5023").at(0 * mm, 0 * mm, 200 * mm)

    c = _feet(Bumper)
    assert c.passed and c.message.startswith("16.1kg on 4 feet"), c.message
    assert "bumper is above the plane it stands on: not a support" in c.message, c.message


def test_mixed_feet_name_each_window():
    class Mixed(Machine):
        def build(self):
            self.base = Base()
            self.weight = Weight(h=self.h).at(self.off, 0 * mm, 12 * mm)
            self.feet = Foot("SORBOTHANE_150_50").at_each([Pose(x * mm, -130 * mm, 0 * mm) for x in (-180, 180)])
            self.more = Foot("SORBOTHANE_150_70").at_each([Pose(x * mm, 130 * mm, 0 * mm) for x in (-180, 180)])

    c = _feet(Mixed)
    windows = {i.name: i.value for i in c.inputs if i.name.endswith(" window")}
    assert windows == {"SORBOTHANE_150_50 window": fd.foot("SORBOTHANE_150_50").window(),
                       "SORBOTHANE_150_70 window": fd.foot("SORBOTHANE_150_70").window()}, windows
    assert c.warns == "foot-load" and "more[0] 4.02kg, more[1] 4.02kg under SORBOTHANE_150_70's" in c.message and \
        "feet[0]" not in c.message, c.message


def test_a_keystone_foot_is_unrated_and_rs_pro_is_found_by_its_number():
    c = _feet(foot="720")
    assert not c.passed and c.code == "bad-check-args" and \
        "720 has no load rating (none recorded from Keystone's catalogue, read for its sizes)" in c.message, c.message
    assert fd.foot("RS PRO 1264314") is fd.RS_PRO_1264314 and fd.RS_PRO_1264314.span() == "up to 54.6kg"
    assert fd.foot("SORBOTHANE_150_50").span() == "3.18kg to 6.35kg"


def test_a_foot_of_your_own_with_no_source_is_declared():
    from aicad.parts import FootSpec

    own = FootSpec("MY_FOOT", "cylinder", 30 * mm, 20 * mm, load_min=2 * kg, load_max=8 * kg)

    class Own(Machine):
        def build(self):
            self.base = Base()
            self.weight = Weight(h=self.h).at(self.off, 0 * mm, 12 * mm)
            self.feet = Foot(spec=own).at_each([Pose(x * mm, y * mm, 0 * mm) for x, y in CORNERS])

    c = _feet(Own)
    [window] = [i for i in c.inputs if i.name == "MY_FOOT window"]
    assert window.provenance == "declared", window


def test_feet_are_named_in_their_numbers_order():
    from aicad.kits.structure.kernel.feet_measured import _in_order

    assert sorted(["m.feet[10]", "m.feet[2]", "m.base", "m.feet[1]"], key=_in_order) == \
        ["m.base", "m.feet[1]", "m.feet[2]", "m.feet[10]"]


# --- batch 8 (M10, carry-over 10): a part hanging below the feet; a foot's window checked -----------------------------


class Plate(Part):
    process = "none"
    material = "steel"

    def build(self):
        self.slab = Box(300 * mm, 300 * mm, 10 * mm)


class Hanging(Machine):
    """A 300 x 300 x 10 steel plate on four SORBOTHANE_150_70 (bottoms at z -19.05), and a 50 x 50 x 80 block whose
    bottom is at z -`drop`, below the feet's plane at 60mm."""

    drop: Length = 60 * mm

    def build(self):
        self.base = Plate()
        self.block = Weight(h=80 * mm).at(0 * mm, 0 * mm, -self.drop)
        self.feet = Foot("SORBOTHANE_150_70").at_each([Pose(x * mm, y * mm, 0 * mm) for x, y in
                                                       [(-130, -130), (130, -130), (130, 130), (-130, 130)]])


def test_a_part_below_the_feet_is_what_the_machine_stands_on():
    """M10: the block reaching 40.95mm below the feet's plane passed, the weight shared over the feet."""
    c = _feet(Hanging)
    assert not c.passed, c.message
    assert "block reaches 41mm below the feet's plane: the machine stands on it, not its feet: longer feet, or " \
           "raise block" in c.message, c.message
    [ok] = build(Hanging(drop=19 * mm)).checks  # its bottom 0.05mm above the plane: the feet carry it
    assert "below the feet's plane" not in ok.message, ok.message


@pytest.mark.parametrize("changes, words", [
    ({"load_min": 2, "load_max": 8}, ["MY_FOOT", "load_min=", "a mass", "2*kg"]),
    ({"load_min": 2 * kg, "load_max": 80 * N}, ["MY_FOOT", "load_max=", "a mass", "80N"]),
    ({"load_min": 8 * kg, "load_max": 2 * kg}, ["MY_FOOT", "load_min= 8kg is over load_max= 2kg"]),
    ({"load_min": -1 * kg, "load_max": 2 * kg}, ["MY_FOOT", "load_min= -1kg", "above zero"]),
])
def test_a_foots_window_is_two_masses_in_order(changes, words):
    """Carry-over 10: a plain number crashed feet_ok, a force or length was read as grams, an inverted or negative
    window was accepted: refused when the foot is built, naming the field."""
    from aicad.parts import FootSpec, PartError

    own = FootSpec("MY_FOOT", "cylinder", 30 * mm, 20 * mm, **changes)
    with pytest.raises(PartError) as exc:
        Foot(spec=own).record()
    for word in words:
        assert word in exc.value.message, exc.value.message


def test_feet_carry_a_third_of_it_on_mars():
    class Travelled(Machine):
        def sims(self):
            yield Sim("Mars", surroundings=Surroundings("mars"))
            yield Sim("same", surroundings=Surroundings(gravity=9.80665))

    rows = {c.name: c for c in build(Travelled()).checks if c.name.startswith("feet_ok")}
    here, mars, same = rows["feet_ok"], rows["feet_ok in 'Mars'"], rows["feet_ok in 'same'"]
    assert mars.measured.value == pytest.approx(here.measured.value * 3.73 / 9.80665) and same.measured.value == here.measured.value
