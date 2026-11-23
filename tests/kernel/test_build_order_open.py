"""GitHub #48: a build order opens a sub-assembly that blocks, so its parts go on in steps between its siblings' (a
block's caps after the crank), and takes two parts that lock each other on together (a piston and its rod, pinned,
down the bore), keeping each opened sub-assembly's own pre-assembly where it can."""
from aicad import Assembly, Box, Part, build, build_order, mm
from aicad.explode import offsets
from aicad.kernel.build_order import orders_of
from aicad.kernel.exploded import explode_nodes, step_units


def _order(cls):
    r = build(cls(), deferred=True)
    [c] = [c for c in r.checks if c.name.startswith("build_order") and c.path == r.built.part.path]
    return r, c


# --- a block's cap goes on after the shaft -------------------------------------------------------------------------


class Housing(Part):
    """A cup: a 60 x 60 x 10 base (z 0..10), walls to z 20 round a 40 x 40 cavity."""

    def build(self):
        self.base = Box(60 * mm, 60 * mm, 10 * mm)
        self.east = Box(10 * mm, 60 * mm, 10 * mm).at(25 * mm, 0 * mm, 10 * mm)
        self.west = Box(10 * mm, 60 * mm, 10 * mm).at(-25 * mm, 0 * mm, 10 * mm)
        self.north = Box(40 * mm, 10 * mm, 10 * mm).at(0 * mm, 25 * mm, 10 * mm)
        self.south = Box(40 * mm, 10 * mm, 10 * mm).at(0 * mm, -25 * mm, 10 * mm)


class Lid(Part):
    def build(self):
        self.body = Box(60 * mm, 60 * mm, 5 * mm).at(0 * mm, 0 * mm, 20 * mm)


class Puck(Part):
    """Fills the cup's cavity under the lid: it leaves only up, through the lid's place."""

    def build(self):
        self.body = Box(38 * mm, 38 * mm, 10 * mm).at(0 * mm, 0 * mm, 10 * mm)


class Block(Assembly):
    def build(self):
        self.housing = Housing()
        self.cap = Lid()


class Rig(Assembly):
    def build(self):
        self.block = Block()
        self.shaft = Puck()

    def checks(self):
        yield build_order(self)


def _steps(r, path):
    [plan] = [p for p in orders_of(r) if p.node == path]
    return plan, [(s.part, *s.companions) for s in plan.steps]


def test_a_blocking_sub_assembly_is_opened_and_its_cap_goes_on_after_the_shaft():
    r, c = _order(Rig)
    assert c.passed, c.message
    plan, steps = _steps(r, "rig")
    assert steps == [("block.housing",), ("shaft",), ("block.cap",)], steps
    assert plan.opened == ("block opened: block.cap goes on after shaft",), plan.opened
    assert plan.verified  # opened only where no order frees them whole: the block and the shaft hold each other
    assert "block opened: block.cap goes on after shaft" in c.message, c.message


def test_the_opened_plan_explodes_its_parts_at_the_parents_level():
    r, c = _order(Rig)
    assert c.passed, c.message
    nodes, _, _ = explode_nodes(r.built, result=r)
    world, skipped = offsets(nodes, 1.0)
    assert skipped == [], skipped
    assert world["rig.block.housing"] == (0.0, 0.0, 0.0)
    assert world["rig.block.cap"][2] > world["rig.shaft"][2] > 0.0, world
    units = step_units(nodes, world)
    assert [u.path for u in units] == ["rig.block.housing", "rig.shaft", "rig.block.cap"], units


# --- a piston and its rod, pinned, lock each other in the bore -----------------------------------------------------


class Bore(Part):
    """A cup round the piston and rod: a 30 x 30 floor (z -25..-20), walls to z 60 round a 20 x 20 bore, close
    enough to the pin's ends that it never leaves along its axis in the bore."""

    def build(self):
        self.floor = Box(30 * mm, 30 * mm, 5 * mm).at(0 * mm, 0 * mm, -25 * mm)
        self.east = Box(5 * mm, 30 * mm, 80 * mm).at(12.5 * mm, 0 * mm, -20 * mm)
        self.west = Box(5 * mm, 30 * mm, 80 * mm).at(-12.5 * mm, 0 * mm, -20 * mm)
        self.north = Box(20 * mm, 5 * mm, 80 * mm).at(0 * mm, 12.5 * mm, -20 * mm)
        self.south = Box(20 * mm, 5 * mm, 80 * mm).at(0 * mm, -12.5 * mm, -20 * mm)


class PistonBody(Part):
    """A 19 x 19 crown (z 50..55) on two bosses (x 6..9 each side) round the pin's 4 x 4 way (y -2..2, z 42..46)."""

    def build(self):
        self.crown = Box(19 * mm, 19 * mm, 5 * mm).at(0 * mm, 0 * mm, 50 * mm)
        for i, x in enumerate((7.5, -7.5)):
            setattr(self, f"top{i}", Box(3 * mm, 19 * mm, 4 * mm).at(x * mm, 0 * mm, 46 * mm))
            setattr(self, f"front{i}", Box(3 * mm, 7.5 * mm, 4 * mm).at(x * mm, 5.75 * mm, 42 * mm))
            setattr(self, f"back{i}", Box(3 * mm, 7.5 * mm, 4 * mm).at(x * mm, -5.75 * mm, 42 * mm))
            setattr(self, f"low{i}", Box(3 * mm, 19 * mm, 2 * mm).at(x * mm, 0 * mm, 40 * mm))


class GudgeonPin(Part):
    def build(self):
        self.body = Box(18 * mm, 4 * mm, 4 * mm).at(0 * mm, 0 * mm, 42 * mm)


class RodBody(Part):
    """A 6 x 6 shank from the floor (z -20) to the pin, an eye round it (z 42..48)."""

    def build(self):
        self.shank = Box(6 * mm, 6 * mm, 62 * mm).at(0 * mm, 0 * mm, -20 * mm)
        self.front = Box(6 * mm, 1 * mm, 4 * mm).at(0 * mm, 2.5 * mm, 42 * mm)
        self.back = Box(6 * mm, 1 * mm, 4 * mm).at(0 * mm, -2.5 * mm, 42 * mm)
        self.top = Box(6 * mm, 6 * mm, 2 * mm).at(0 * mm, 0 * mm, 46 * mm)


class PistonSet(Assembly):
    def build(self):
        self.piston = PistonBody()
        self.pin = GudgeonPin()


class RodSet(Assembly):
    def build(self):
        self.rod = RodBody()


class Cylinder(Assembly):
    def build(self):
        self.bore = Bore()
        self.piston = PistonSet()
        self.rod = RodSet()

    def checks(self):
        yield build_order(self)


def test_a_piston_and_rod_pinned_go_down_the_bore_together():
    r, c = _order(Cylinder)
    assert c.passed, c.message
    _, steps = _steps(r, "cylinder")
    assert steps[0] == ("bore",), steps
    assert len(steps) == 2 and set(steps[1]) == {"piston.piston", "piston.pin", "rod"}, steps
    assert "piston and rod lock each other here" in c.message, c.message
    # the bench order: the pin goes in last, through the piston's bosses and the rod's eye
    note = next(n for n in c.message.splitlines() if "lock each other" in n)
    assert note.index("piston.pin), then fitted") > note.index("rod"), note


def test_a_pair_that_no_bench_order_puts_together_is_no_lock():
    """A pin with a head at both ends through a plate (`test_f1_build_order.Locked`) still has no order: the two
    lock each other, but nothing puts them together on the bench either."""

    class Plate(Part):
        def build(self):
            self.left = Box(10 * mm, 30 * mm, 5 * mm).at(-10 * mm, 0 * mm, 0 * mm)
            self.front = Box(10 * mm, 10 * mm, 5 * mm).at(0 * mm, 10 * mm, 0 * mm)
            self.right = Box(10 * mm, 30 * mm, 5 * mm).at(10 * mm, 0 * mm, 0 * mm)
            self.back = Box(10 * mm, 10 * mm, 5 * mm).at(0 * mm, -10 * mm, 0 * mm)

    class Rivet(Part):
        def build(self):
            self.foot = Box(16 * mm, 16 * mm, 2 * mm).at(0 * mm, 0 * mm, -2 * mm)
            self.shaft = Box(6 * mm, 6 * mm, 7 * mm).at(0 * mm, 0 * mm, 0 * mm)
            self.head = Box(16 * mm, 16 * mm, 2 * mm).at(0 * mm, 0 * mm, 5 * mm)

    class Riveted(Assembly):
        def build(self):
            self.plate = Plate()
            self.rivet = Rivet()

        def checks(self):
            yield build_order(self)

    _, c = _order(Riveted)
    assert not c.passed and c.code == "no-build-order", c.message
    assert c.message.startswith("build_order: no order frees plate, rivet"), c.message


def test_whole_sub_assemblies_that_work_are_not_opened():
    """Block alone (housing and cap) has an order with nothing opened: its record is as before #48's (no opened
    field), so a model whose sub-assemblies come off whole keeps its fab pack."""

    class Alone(Assembly):
        def build(self):
            self.block = Block()
            self.other = Lid().at(0 * mm, 0 * mm, 30 * mm)

        def checks(self):
            yield build_order(self)

    r, c = _order(Alone)
    assert c.passed, c.message
    plan, steps = _steps(r, "alone")
    assert steps == [("block",), ("other",)] and plan.opened == (), steps
    assert "opened" not in c.message
    assert len(c.measured) == 7, c.measured  # the record's fields as before
