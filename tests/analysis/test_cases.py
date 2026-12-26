"""Sims and limits as a build checks them: every check that rests on what a sim gives runs again in it, and a limit nothing
can show is a failure."""

import pytest

from aicad import Assembly, Box, Datum, N, Part, Sim, Thing, W, build, degC, given, hour, limit, minute, mm
from aicad.core.graph import ModelError
from aicad.core.situation import Case, Phase
from aicad.kits import thermal
from aicad.kits.structure import Load, Support, holds_ok


class Bar(Part):
    material = "petg"

    def build(self):
        self.body = Box(60 * mm, 10 * mm, 5 * mm)


OUTSIDE = Bar()


class Beam(Part):
    process, material = "fdm", "petg"

    def build(self):
        self.body = Box(100 * mm, 10 * mm, 10 * mm)
        self.held = Datum.frame(at=(-50 * mm, 0 * mm, 5 * mm), normal="-x")
        self.free = Datum.frame(at=(50 * mm, 0 * mm, 5 * mm), normal="+x")
        self.port("root", self.held)
        self.port("tip", self.free)


class Room(Thing):
    temperature = 21 * degC


class Bench(Assembly):
    top = 60

    def build(self):
        self.bar = Bar()
        limit(self.bar, "temperature", at_most=self.top * degC)


def rows(asm, **kw):
    return {r.name: r for r in build(asm, **kw).checks}


def test_a_limit_is_read_at_rest_and_in_every_phase_of_every_sim():
    class Summer(Bench):
        def sims(self):
            yield Sim("day", phases=[Phase("noon", given(self.bar, temperature=80 * degC)),
                                     Phase("night", given(self.bar, temperature=10 * degC))])

    got = rows(Summer())
    label = "summer.bar temperature at most 60 °C"
    assert {name: r.status for name, r in got.items() if name.startswith(label)} == {
        label: "pass", f"{label} in 'day: noon'": "fail", f"{label} in 'day: night'": "pass"}
    broken = got[f"{label} in 'day: noon'"]
    assert broken.code == "limit-broken" and broken.measured == 80.0 and "given in 'day: noon'" in broken.message


def test_a_limit_on_a_facet_nothing_gives_is_not_shown():
    class Loop(Bench):
        def build(self):
            super().build()
            limit(self.bar, "strain", at_most=0.001)

    [row] = [r for r in build(Loop()).checks if "strain" in r.name]
    assert row.status == "fail" and row.code == "not-shown" and "nothing solves it here" in row.message


@pytest.mark.parametrize("values, why", [
    ({"temperature": 80 * mm}, "give a plain number of °C"),
    ({"warmth": 3}, "no facet 'warmth'"),
    ({"first_mode": 40}, "nothing in the design reads first_mode"),
    ({"strain": 0.1}, "nothing in the design reads strain"),
])
def test_a_sim_the_design_cannot_answer_is_said_once(values, why):
    class Odd(Bench):
        def sims(self):
            yield Sim("odd", given(self.bar, **values))

    got = rows(Odd())
    assert got["sim 'odd'"].status == "fail" and got["sim 'odd'"].code == "bad-sim" and why in got["sim 'odd'"].message
    assert not any("in 'odd'" in name for name in got)


def test_a_given_of_an_assembly_holds_below_it_and_the_nearest_wins():
    class Two(Assembly):
        def build(self):
            self.a, self.b = Bar(), Bar().at(x=0 * mm, y=20 * mm)
            limit(self, "temperature", at_most=60 * degC)

        def sims(self):
            yield Sim("oven", given(self, temperature=70 * degC), given(self.a, temperature=20 * degC))
            yield Sim("all fine", given(self, temperature=30 * degC))

    got = rows(Two())
    broken = got["two temperature at most 60 °C in 'oven'"]
    assert broken.status == "fail" and "two is 70" in broken.message or "two.b is 70" in broken.message
    assert got["two temperature at most 60 °C in 'all fine'"].status == "pass"


def test_a_things_own_value_is_what_it_has_at_rest_and_a_sim_gives_another():
    class House(Assembly):
        def build(self):
            self.bar, self.room = Bar(), Room()
            limit(self.room, "temperature", at_most=30 * degC)

        def checks(self):
            yield thermal.network(ambient=self.room)

        def sims(self):
            yield Sim("heatwave", given(self.room, temperature=41 * degC))

    got = rows(House(), level="heavy")
    assert got["house.room temperature at most 30 °C"].measured == 21.0
    assert got["house.room temperature at most 30 °C in 'heatwave'"].status == "fail"


def test_a_design_check_that_rests_on_a_given_facet_runs_again_in_each_sim():
    class Arm(Assembly):
        def build(self):
            self.bar = Beam()

        def checks(self):
            yield holds_ok(self.bar, loads=Load(self.bar.tip, (0 * N, 0 * N, -2 * N), kind="short"),
                           supports=Support(self.bar.root, "fixed"), name="arm holds")

        def sims(self):
            yield Sim("sun", given(self, temperature=75 * degC))
            yield Sim("mild", given(self.bar, temperature=25 * degC))

    got = rows(Arm())
    assert got["arm holds"].status == "pass" and got["arm holds in 'sun'"].status == "fail"
    assert got["arm holds in 'mild'"].status == "pass"


@pytest.mark.parametrize("make, why", [
    (lambda s: limit(s.bar, "temperature", at_least=50 * degC, at_most=10 * degC), "is over at_most"),
    (lambda s: limit(s.bar, "temperature", at_most=-400 * degC), "is over -273"),
    (lambda s: limit(s.bar, "temprature", at_most=40 * degC), "no facet 'temprature'"),
    (lambda s: limit(OUTSIDE, "temperature", at_most=40 * degC), "is not in odd"),
])
def test_a_limit_nothing_could_be_read_against_is_refused_at_its_line(make, why):
    class Odd(Assembly):
        def build(self):
            self.bar = Bar()
            make(self)

    result = build(Odd())
    [row] = [r for r in result.checks if r.status == "fail"]
    assert row.code == "bad-sim" and why in row.message and "test_cases.py" in row.source


class Warm(Assembly):
    """A 0.5W block in a room, its temperature solved."""

    networks = 1

    def build(self):
        self.block, self.room = Bar(), Room()
        limit(self.block, "temperature", at_most=70 * degC)

    def checks(self):
        yield thermal.source(self.block, 0.5 * W)
        for k in range(self.networks):
            yield thermal.network(ambient=self.room, name=f"net{k}")

    def sims(self):
        yield Sim("heatwave", given(self.room, temperature=60 * degC))


def test_a_solved_facet_follows_the_room_from_sim_to_sim():
    got = rows(Warm(), level="heavy")
    label = "warm.block temperature at most 70 °C"
    rest, hot = got[label], got[f"{label} in 'heatwave'"]
    assert hot.measured - rest.measured == pytest.approx(39, abs=6)  # radiation sheds a little more from a warm room
    assert rest.status == "pass" and hot.status == "fail" and "thermal.network" in hot.message
    assert "60°C ambient" in got["net0 in 'heatwave'"].message


def test_a_limit_is_left_to_the_level_its_analysis_runs_at():
    result = build(Warm())
    assert not [r for r in result.checks if "temperature at most" in r.name]
    assert {"warm.block temperature at most 70 °C"} <= {a["name"] for a in result.to_dict()["above"]["heavy"]["never"]}


def test_two_analyses_that_solve_one_value_are_refused_by_what_reads_it():  # #289
    got = rows(type("Warm", (Warm,), {"networks": 2})(), level="heavy")
    row = got["warm.block temperature at most 70 °C"]
    assert row.status == "fail" and row.code == "facet-two-writers" and "make each situation a Sim" in row.message


def test_a_sim_cannot_give_what_an_analysis_solves():
    class Both(Warm):
        def sims(self):
            yield Sim("held", given(self.block, temperature=60 * degC))

    row = rows(Both(), level="heavy")["both.block temperature at most 70 °C in 'held'"]
    assert row.status == "fail" and row.code == "bad-sim" and "give the room's" in row.message


def test_a_case_may_have_the_design_stand_another_way():
    """A manufacturing step's body, a raised arm: the case's own tree is what its checks are measured on."""
    seen = []

    class Thin(Bench):
        def sims(self):
            cool = given(self.bar, temperature=30 * degC)
            half = Case("half made", cool, tree=lambda node: seen.append(node) or node)
            yield type("Route", (Sim,), {"cases": lambda s: [half]})("route", cool)

        def checks(self):
            yield thermal.network(ambient=20)

    build(Thin(), level="heavy")
    assert seen


class Toasty(Assembly):
    """A bar with 0.2 W in it, in a room."""

    around = None

    def build(self):
        self.bar, self.room = Bar(), Room()

    def checks(self):
        yield thermal.source(self.bar, 0.2 * W)
        yield thermal.network(ambient=self.room if self.around is None else self.around)
        yield thermal.temps_ok(self.bar, below=90)


def test_a_room_given_that_nothing_names_is_a_sim_that_says_nothing():
    class Typed(Toasty):
        around = 25

        def sims(self):
            yield Sim("hot room", given(self.room, temperature=80 * degC))

    got = rows(Typed(), level="heavy")["sim 'hot room'"]
    assert got.status == "fail" and "nothing in the design reads typed.room's temperature" in got.message


def test_a_check_in_a_sim_is_left_to_the_level_its_temperature_is_solved_at():
    class Held(Toasty):
        def build(self):
            super().build()
            self.arm = Beam().at(0 * mm, 40 * mm)

        def checks(self):
            yield from super().checks()
            yield holds_ok(self.arm, loads=Load(self.arm.tip, (0 * N, 0 * N, -2 * N), kind="short"),
                           supports=Support(self.arm.root, "fixed"), name="arm holds")

        def sims(self):
            yield Sim("oven", given(self.room, temperature=78 * degC))

    fast, heavy = rows(Held(), level="fast"), rows(Held(), level="heavy")
    assert "arm holds" in fast and "arm holds in 'oven'" not in fast
    assert heavy["arm holds in 'oven'"].status == "fail"


def test_a_room_that_only_its_own_limit_reads_changes_nothing():
    class Apart(Bench):
        def build(self):
            super().build()
            self.room = Room()
            limit(self.room, "temperature", at_most=50 * degC)

        def sims(self):
            yield Sim("heatwave", given(self.room, temperature=41 * degC))

    got = rows(Apart())["sim 'heatwave'"]
    assert got.status == "fail" and "nothing in the design reads apart.room's temperature" in got.message


def test_a_limit_for_what_no_sim_does_is_refused():
    class Typo(Bench):
        def build(self):
            super().build()
            limit(self.bar, "temperature", at_most=5 * degC, during="coolling")

        def sims(self):
            yield Sim("day", given(self.bar, temperature=30 * degC), doing="cooling")

    [row] = [r for r in build(Typo()).checks if r.status == "fail"]
    assert row.code == "bad-sim" and "is read in no sim: the sims are doing 'cooling'" in row.message


def test_a_sim_that_gives_nothing_is_refused():
    with pytest.raises(ModelError, match="gives nothing"):
        Sim("quiet")


def test_a_case_of_a_process_is_not_solved_by_how_the_design_serves():
    """A part is cut at the shop's temperature, whatever its own network says it runs at."""
    class Cut(Toasty):
        def build(self):
            super().build()
            limit(self.bar, "temperature", at_most=22 * degC, during="making")

        def sims(self):
            cool = given(self.bar, temperature=20 * degC)
            yield type("Route", (Sim,), {"cases": lambda s: [Case("op10", cool, during="making")]})("route", cool)

    got = rows(Cut(), level="heavy")
    assert got["cut.bar temperature at most 22 °C in 'op10'"].status == "pass"
    assert not any("op10" in name for name in got if "limit" not in name and "temps_ok" in name)


class Block(Part):
    """An aluminium block, 100 x 60 x 40 mm: 0.24 kg, 0.031 m² of surface."""

    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 40 * mm)


class Warming(Assembly):
    """A block with a heater in it, in a room."""

    def build(self):
        self.block, self.room = Block(), Room()
        limit(self.block, "temperature", at_most=35 * degC)

    def checks(self):
        yield thermal.source(self.block, 0.0 * W)
        yield thermal.network(ambient=self.room, convection=thermal.convection(5.0))
        yield thermal.temps_ok(self.block, below=40)

    def sims(self):
        yield Sim("a hot spell", given(self.room, temperature=21 * degC), over=10 * hour, phases=[
            Phase("oven opened", given(self.room, temperature=60 * degC), at=1 * hour, lasting=self.spell)])

    spell = 10 * minute


def test_a_sim_in_time_is_read_at_its_worst():
    """The room is hot for ten minutes: the block, slow to warm, never gets near it; left three hours, it does."""
    short, long = rows(Warming(), level="heavy"), rows(type("Long", (Warming,), {"spell": 3 * hour})(), level="heavy")
    name = "{}.block temperature at most 35 °C in 'a hot spell'"
    got = short[name.format("warming")]
    assert got.status == "pass" and "1h10m into a hot spell, its worst" in got.message, got.message
    holds, warm = 0.24 * 2.7 * 880, 21.0  # J/K; °C
    for _ in range(6000):  # a tenth of a second at a time, by h and by radiation
        warm += 0.1 * 0.0248 * (5.0 * (60 - warm) + 0.09 * 5.670374419e-8 * (333.15 ** 4 - (warm + 273.15) ** 4)) / holds
    assert got.measured == pytest.approx(warm, abs=0.02)
    late = long[name.format("long")]
    assert late.status == "fail" and "4h00m into" in late.message
    assert [r.status for n, r in long.items() if "temps_ok" in n] == ["pass", "fail"]


def test_how_fast_a_part_of_an_unknown_material_warms_is_not_guessed():
    class Odd(Warming):
        def build(self):
            super().build()
            self.block.material = "carbide"

    got = next(r for n, r in rows(Odd(), level="heavy").items() if n.startswith("odd.block temperature") and "in '" in n)
    assert got.status == "fail" and got.code == "not-shown" and "specific_heat" in got.message


def test_what_a_limit_foretells_says_when_and_in_what_it_is_read():
    """A reading of the made thing (`aicad canary`) in a sim in time: at its worst moment, with every phase named."""
    got = rows(Warming(), level="heavy")["warming.block temperature at most 35 °C in 'a hot spell'"]
    [f] = got.foretells
    assert (f.stage, f.unit, f.at_most, f.likely) == ("running", "°C", 35.0, got.measured) and f.low < f.likely < f.high
    assert "1h10m into it" in f.how and "to 1h10m warming.room temperature 60.0 °C" in f.how
    assert "typical" in f.assumes[1] and "derived" in f.assumes[-1]  # guesses before what is worked out from them
