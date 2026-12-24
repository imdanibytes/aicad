"""F1 Task 4 (spec §1): the BOM's rows, ids and sources; alike parts grouped across the tree; buy(); the screws and
sub-parts a bought part comes with; CSV, Markdown and JSON."""
import csv
import io
import json

import pytest

from aicad import M5, Assembly, Box, Holes, Part, Pose, build, buy, hole, mm, screw_fits, xyz
from aicad.fab.bom import bom_csv, bom_json, bom_md
from aicad.kernel import fab_bom
from aicad.kernel.fab_bom import bom_build, bom_rows
from aicad.kits.mech import Rail
from aicad.traits import has


class Cap(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 8 * mm)
        self.holes = Holes(hole.clearance(M5), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class OtherCap(Cap):  # another class, the same body: grouped (spec §1.1, "across patterns and classes")
    pass


class Shim(Cap):
    own_row = True


class Kit(Assembly):
    def build(self):
        self.cap_a = Cap().at(0 * mm, 0 * mm, 0 * mm)
        self.cap_b = OtherCap().at(50 * mm, 0 * mm, 0 * mm)
        self.shim = Shim().at(100 * mm, 0 * mm, 0 * mm)
        self.rails = Rail("MGN12", 200 * mm).at_each([Pose(0 * mm, y * mm, 40 * mm) for y in (-40, 40)])

    def checks(self):
        yield buy("Mean Well LRS-350-24", 1, why="the 24V supply")
        yield buy("Loctite 243", 10, unit="ml", why="the BK10 lock nuts", source="https://www.loctite.com/")


@pytest.fixture(scope="module")
def kit():
    r = build(Kit(), checks=False)
    assert r.ok
    return r


def test_alike_parts_across_classes_are_one_row_and_own_row_keeps_its_own(kit):
    rows, _ = bom_rows(kit, kit.profile)
    made = [r for r in rows if r.kind == "made"]
    assert [(r.qty, r.used_on) for r in made] == [(2, "cap_a, cap_b"), (1, "shim")], made


def test_ids_by_kind_in_tree_order(kit):
    rows, _ = bom_rows(kit, kit.profile)
    assert [r.id for r in rows if r.kind == "made"] == ["P01", "P02"]
    bought = [(r.id, r.designation, r.source) for r in rows if r.kind == "bought"]
    assert bought[-2:] == [("B01", "Mean Well LRS-350-24", "declared"), ("B02", "Loctite 243", "declared")], bought


def test_a_bought_row_carries_its_spec_and_its_source(kit):
    rows, _ = bom_rows(kit, kit.profile)
    [rail] = [r for r in rows if r.kind == "stock" and r.designation.startswith("MGN12")]
    assert (rail.designation, rail.qty, rail.unit) == ("MGN12 rail 200mm", 2, "each"), rail
    assert rail.source.startswith("http"), rail  # RailSpec's own Source


def test_a_made_rows_stock_is_its_blank_in_the_shop_frame(kit):
    rows, _ = bom_rows(kit, kit.profile)
    [cap] = [r for r in rows if r.id == "P01"]
    assert cap.stock.startswith("30 x 20 x 8 mm") and cap.process == "cnc" and cap.material == "6061", cap
    assert cap.frame["rotation"] and len(cap.frame["shift"]) == 3


def test_buy_refuses_without_why_and_names_the_fix():
    class Bad(Assembly):
        def build(self):
            self.cap = Cap()

        def checks(self):
            yield buy("PSU", 1, why="")

    r = build(Bad(), checks=False)
    with pytest.raises(Exception) as err:
        bom_rows(r, r.profile)
    assert 'buy("PSU", 1, why="what it is for")' in str(err.value), err.value


def test_records_are_not_checks():
    class A(Kit):
        def checks(self):
            yield from super().checks()
            yield screw_fits(M5, 16 * mm, through=self.cap_a.holes, into=self.cap_b.holes)

    r = build(A())
    assert [c.name for c in r.checks if c.name.startswith("buy")] == []
    assert len([c for c in r.checks if c.name.startswith("screw_fits")]) == 1


def test_three_formats_hold_the_same_rows(kit):
    rows, _ = bom_rows(kit, kit.profile)
    table = list(csv.DictReader(io.StringIO(bom_csv(rows))))
    assert [t["id"] for t in table] == [r.id for r in rows]
    assert list(table[0]) == ["id", "designation", "qty", "unit", "process", "material", "colour", "stock", "file",
                              "used on", "source", "note", "comes with"]
    data = json.loads(bom_json(rows, {"sha": "x"}))
    assert [d["id"] for d in data["rows"]] == [r.id for r in rows]
    md = bom_md(rows, {"sha": "x"})
    assert "| P01 |" in md and "## Fasteners" in md
    assert "washers: 0, none in the model" not in md and "None in the model: screws, washers." in md  # a line


def test_a_fastener_section_is_never_empty():
    class Bare(Assembly):
        def build(self):
            self.cap = Cap()

    r = build(Bare(), checks=False)
    rows, _ = bom_rows(r, r.profile)
    assert [r.designation for r in rows if r.kind == "fastener"] == ["screws: 0, none in the model",
                                                                     "washers: 0, none in the model"], rows


def test_what_a_part_comes_with_names_its_row():
    """A ball nut comes with its screw (`supplied_with`), a coupler brings its clamp screws: "comes with" rows, never
    items to buy apart."""
    from aicad.kits.mech import BallNut, BallScrew, Coupler

    class Drive(Assembly):
        def build(self):
            self.screw = BallScrew("SFU1204", 400 * mm)
            self.nut = BallNut("SFU1204")
            self.coupler = Coupler(6.35 * mm, 8 * mm, kind="slit")
            self.coupler2 = Coupler(6.35 * mm, 8 * mm, kind="slit").at(100 * mm, 0 * mm, 0 * mm)

    r = build(Drive(), checks=False)
    assert r.ok
    rows, gaps = bom_rows(r, r.profile)
    [screw] = [x for x in rows if x.kind == "stock" and "ball screw" in x.designation]
    [nut] = [x for x in rows if x.designation.startswith("SFU1204") and x.kind == "bought"]
    assert nut.comes_with == f"{screw.id} {screw.designation}", (nut, screw)
    clamp = [x for x in rows if x.kind == "fastener" and x.comes_with]
    assert clamp and all(x.comes_with.startswith("B") for x in clamp) and len(clamp) == 1 and clamp[0].qty == 4, clamp  # two couplers, one row
    assert clamp[0].source == f"comes with {clamp[0].comes_with.split()[0]}", clamp
    md = bom_md(rows, {})
    assert "## Comes with" in md and "comes with" in md



def test_buy_rows_merge_without_a_blank_used_on_entry():
    """A buy on the root has no "used on"; the same item bought again in a sub-assembly must not start with ", "."""
    class Sub(Assembly):
        def build(self):
            self.cap = Cap()

        def checks(self):
            yield buy("Glue", 1, why="the sub's")

    class Top(Assembly):
        def build(self):
            self.a = Sub()
            self.b = Sub().at(50 * mm, 0 * mm, 0 * mm)

        def checks(self):
            yield buy("Glue", 2, why="the root's")

    r = build(Top(), checks=False)
    [glue] = [x for x in bom_rows(r, r.profile)[0] if x.designation == "Glue"]
    assert (glue.qty, glue.used_on) == (4, "a, b"), glue


def test_buy_rows_after_a_model_read_are_kept_outside_a_check_run():
    """The depth probes' blower: a checks() that reads the model (centre_of_mass) before its buy() rows lost them
    when the BOM read the records outside a check run (the fab pack from a cached build)."""
    from aicad import centre_of_mass

    class Balanced(Assembly):
        def build(self):
            self.cap = Cap()

        def checks(self):
            centre_of_mass(self.cap)
            yield buy("Set screw", 2, why="holds the hub")

    r = build(Balanced(), checks=False)
    assert [x.designation for x in bom_rows(r, r.profile)[0] if x.designation == "Set screw"] == ["Set screw"]


def test_a_bought_part_with_no_source_is_a_gap_not_a_blank_or_a_quiet_label():
    class Bolt(Part):
        process = "none"

        def build(self):
            self.body = Box(5 * mm, 5 * mm, 5 * mm)

    class Top(Assembly):
        def build(self):
            self.bolt = Bolt()

    r = build(Top(), checks=False)
    rows, gaps = bom_rows(r, r.profile)
    [bolt] = [x for x in rows if x.kind == "bought"]
    assert bolt.source and "bolt" in " ".join(g.where for g in gaps).lower(), (bolt, gaps)
    assert all(g.what and g.fill for g in gaps)


def test_buy_adds_no_check_and_changes_no_other():
    """The same model with and without `buy` runs the same checks (the router stays at 332)."""
    class Plain(Kit):
        def checks(self):
            yield screw_fits(M5, 16 * mm, through=self.cap_a.holes, into=self.cap_b.holes)

    class WithBuy(Kit):
        def checks(self):
            yield buy("PSU", 1, why="power")
            yield screw_fits(M5, 16 * mm, through=self.cap_a.holes, into=self.cap_b.holes)
            yield buy("Glue", 1, why="sticking")

    a, b = build(Plain()), build(WithBuy())
    assert [c.name for c in a.checks] == [c.name for c in b.checks] and len(a.checks) >= 1
    assert len(a.checks) == len(b.checks)


def test_ids_are_stable_across_builds(kit):
    first = [r.id + r.designation for r in bom_rows(kit, kit.profile)[0]]
    again = build(Kit(), checks=False)
    assert first == [r.id + r.designation for r in bom_rows(again, again.profile)[0]]


class Case(Assembly):
    def build(self):
        self.shell = Shim()


class Accessory(Part):
    process = "none"
    supplied_with = "Case"

    def build(self):
        self.body = Box(5 * mm, 5 * mm, 5 * mm)


def test_a_part_may_come_with_an_assembly_or_a_made_part():
    """#190: the host was looked up among the bought parts alone, a KeyError for any other."""
    class Strap(Accessory):
        supplied_with = "Shim"

    class Kit(Assembly):
        def build(self):
            self.case = Case()
            self.extra = Accessory().at(50 * mm, 0 * mm, 0 * mm)
            self.strap = Strap().at(80 * mm, 0 * mm, 0 * mm)

    r = build(Kit(), checks=False)
    bom = bom_build(r, r.profile)
    made = bom.row_of["kit.case.shell"]
    assert bom.row_of["kit.extra"].comes_with == "case"
    assert bom.row_of["kit.strap"].comes_with == f"{made.id} {made.designation}"


def test_a_cable_of_unread_length_is_a_row_beside_the_metres(monkeypatch):
    """#190: one cable (`each`) and 0.5m of another were summed to 1.5 and cut to 1."""
    from tests.mech.test_bundle import Shared

    from types import SimpleNamespace as N

    r = build(Shared(), checks=False)
    paths = sorted(n.part.path for n, _ in fab_bom._leaves(r.built) if has(n.part, "cable"))
    records = {p: {"given": N(value=""), "cut": N(value=400 * mm), "band": N(value=100 * mm)} for p in paths[1:]}
    monkeypatch.setattr("aicad.kits.wiring.kernel.fab_harness.HarnessPack.records", (records, []))
    bom = bom_build(r, r.profile)
    unread = bom.row_of[paths[0]]
    assert (unread.qty, unread.unit) == (1, "each")
    metres = {bom.row_of[p].id: bom.row_of[p] for p in paths[1:]}
    assert all(x.unit == "m" for x in metres.values())
    assert sum(x.qty for x in metres.values()) == pytest.approx(0.5 * len(paths[1:]))


class Bolted(Assembly):
    """Two caps on one plate: an M5 tapped into it, an M5 through it to a nut."""

    def build(self):
        class Plate(Part):
            process = "cnc"
            material = "aluminium_6061"

            def build(self):
                self.body = Box(60 * mm, 20 * mm, 8 * mm)
                self.tapped = Holes(hole.tapped(M5), at=[xyz(x=-15 * mm, y=0 * mm)]).through(self.body.top)
                self.clear = Holes(hole.clearance(M5), at=[xyz(x=15 * mm, y=0 * mm)]).through(self.body.top)

        class Top(Part):
            process = "cnc"
            material = "aluminium_6061"

            def build(self):
                self.body = Box(60 * mm, 20 * mm, 8 * mm)
                self.holes = Holes(hole.clearance(M5), at=[xyz(x=x * mm, y=0 * mm) for x in (-15, 15)]).through(
                    self.body.top)

        self.plate = Plate()
        self.top = Top().at(0 * mm, 0 * mm, 8 * mm)


def test_a_screw_with_a_nut_beyond_is_counted_apart_from_one_without():
    """#182: the two were one row, so there was a nut for each screw or for none, by which came first."""
    from aicad.kernel.fab_screws import fasteners, screw_rows

    r = build(Bolted(), checks=False)
    rows, _ = screw_rows(r.built, r.profile)
    assert sorted((x.count, len(x.goes_into)) for x in rows) == [(1, 0), (1, 1)], rows
    assert [f.qty for f in fasteners(rows, [], []) if "nut" in f.designation] == [1]


def test_a_joints_screws_are_the_bought_row_not_the_ones_a_part_comes_with(monkeypatch):
    """#182: the last row of a designation gave its id, so a screw a bought part brings took the joint's place."""
    from types import SimpleNamespace as N

    r = build(Bolted(), checks=False)
    before = bom_build(r, r.profile)
    [(name, ident)] = [(k, v) for k, v in before.fastener_ids.items() if k.startswith("ISO 4762")][:1]
    monkeypatch.setattr(fab_bom, "supplied_rows",
                        lambda root: [("bolted.top", N(designation=name, qty=2, why="in its bag"))])
    after = bom_build(r, r.profile)
    assert after.fastener_ids[name] == ident
    [extra] = [x for x in after.rows if x.designation == name and x.comes_with]
    assert extra.qty == 2 and extra.id != ident
