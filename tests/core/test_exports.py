"""Exports (A1 spec §2, §9.1): a part port and a motion port, each re-exported a level at a time; what an export
stands for; the refusals, each naming the port to add."""
import pytest

from aicad import Assembly, Box, Part, build, joint, mm
from aicad.checks import check_part
from aicad.core.graph import EncapsulationError, ModelError
from aicad.core.part import DuplicateNameError, export_gap, export_target, port_origin
from aicad.core.part_class import export_hint
from aicad.kits import mech
from aicad.profile import Profile


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("top", self.body.top)


class Head(Assembly):
    """A pen on a lift, and a frame it does not export."""

    def build(self):
        self.pen = Block()
        self.frame = Block().at(0 * mm, 30 * mm, 0 * mm)
        self.lift = mech.Slide(self.pen, along="+z", range=(0 * mm, 5 * mm))
        self.port("pen", self.pen)
        self.port("lift", self.lift)


class Gantry(Assembly):
    """Re-exports its head's pen and lift a level up."""

    def build(self):
        self.head = Head().at(0 * mm, 0 * mm, 20 * mm)
        self.port("pen", self.head.pen)
        self.port("lift", self.head.lift)


class Machine(Assembly):
    def build(self):
        self.gantry = Gantry().at(100 * mm, 0 * mm, 0 * mm)


def _machine() -> Machine:
    return Machine().record()


def test_a_part_port_exports_a_child_under_its_own_name():
    head = Head().record()
    port = head.ports["pen"]
    assert port.kind == "part" and export_target(port) is head.pen
    assert head.pen is head.__dict__["pen"]  # self.head.pen is still the part itself


def test_a_part_port_re_exported_a_level_up_stands_for_the_part():
    m = _machine()
    pen = m.gantry.pen  # the gantry has no child "pen": its port
    assert pen.kind == "part" and pen.via is m.gantry.head.ports["pen"]
    assert export_target(pen) is m.gantry.head.pen and port_origin(pen) is m.gantry.head.ports["pen"]
    assert pen.top is m.gantry.head.pen.top  # what the part has, through its export
    assert check_part(pen, "x", None) is m.gantry.head.pen


def test_a_motion_port_re_exported_a_level_up_stands_for_the_motion():
    m = _machine()
    lift = m.gantry.ports["lift"]
    assert lift.kind == "motion" and export_target(lift) is m.gantry.head.lift
    moved = m.gantry.lift.to(2 * mm)  # the motion's own .to(), through its export
    assert moved.label == "pen at 2mm" and [u for u, _ in moved.moves] == [m.gantry.head.pen]


def test_an_unexported_grandchild_names_every_export_missing():
    m = _machine()
    missing = export_gap(m, m.gantry.head.frame)
    assert [(level.path, call) for level, call in missing] == [
        ("machine.gantry.head", 'self.port("frame", self.frame)'),
        ("machine.gantry", 'self.port("frame", self.head.frame)')]
    assert export_hint(missing) == ('add self.port("frame", self.frame) in Head.build(), and '
                                    'self.port("frame", self.head.frame) in Gantry.build()')
    assert export_gap(m, m.gantry.head.pen) == []  # exported all the way
    assert export_gap(m.gantry, m.gantry.head) == []  # a direct child


def test_re_exporting_an_unexported_part_is_refused_naming_the_port():
    class Leaky(Assembly):
        def build(self):
            self.head = Head()
            self.port("frame", self.head.frame)

    with pytest.raises(EncapsulationError) as err:
        Leaky().record()
    assert 'add self.port("frame", self.frame) in Head.build()' in err.value.message
    assert err.value.message.endswith("(aicad help addressing)")


def test_a_motion_port_of_another_assemblys_parts_is_refused():
    class Reaching(Assembly):
        def build(self):
            self.head = Head()
            self.slide = mech.Slide(self.head.frame, along="+x", range=(0 * mm, 5 * mm))
            self.port("slide", self.slide)

    with pytest.raises(ModelError) as err:
        Reaching().record()
    assert err.value.code == "bad-port" and "a motion of this assembly's own children" in err.value.message


def test_an_export_takes_no_face_hardware_or_load():
    class Loaded(Assembly):
        def build(self):
            self.pen = Block()
            self.port("pen", self.pen, load="down")

    with pytest.raises(ModelError) as err:
        Loaded().record()
    assert err.value.code == "bad-port" and "for the parent's checks only" in err.value.message


def test_a_part_port_shares_a_name_with_its_own_child_only():
    class Clash(Assembly):
        def build(self):
            self.pen = Block()
            self.other = Block()
            self.port("pen", self.other)

    with pytest.raises(DuplicateNameError):
        Clash().record()


def test_a_part_not_below_is_refused():
    class Stray(Assembly):
        def build(self):
            self.port("mount", Block())

    with pytest.raises(ModelError) as err:
        Stray().record()
    assert err.value.code == "bad-port" and "which is not below stray" in err.value.message


def test_joint_refuses_an_export():
    class Joined(Assembly):
        def build(self):
            self.gantry = Gantry()
            self.cap = Block()
            joint(self.gantry.pen, self.cap.top)

    with pytest.raises(ModelError) as err:
        Joined().record()
    assert err.value.code == "bad-joint" and "is a part port, an export for checks" in err.value.message


def test_an_export_is_never_an_unused_port():
    result = build(Machine(), Profile(process="fdm", material="petg"))
    assert not [d for d in result.diagnostics if d.code == "unused-port" and d.path.endswith((".pen", ".lift"))]


# A1 batch fixes (T1 review): three levels, the one-level form, a pattern's instance, an unexported motion at a child.


class Rig(Assembly):
    """Re-exports its gantry's pen and lift: a third level."""

    def build(self):
        self.gantry = Gantry()
        self.port("pen", self.gantry.pen)
        self.port("lift", self.gantry.lift)


class Shop(Assembly):
    def build(self):
        self.rig = Rig().at(0 * mm, 50 * mm, 0 * mm)


def test_a_part_and_a_motion_re_exported_three_levels_up_stand_for_themselves():
    shop = Shop().record()
    head = shop.rig.gantry.head
    assert export_target(shop.rig.pen) is head.pen and port_origin(shop.rig.pen) is head.ports["pen"]
    assert export_target(shop.rig.ports["lift"]) is head.lift
    assert export_gap(shop, head.pen) == []


def test_from_the_third_level_up_the_hint_forwards_each_childs_export():
    shop = Shop().record()
    missing = export_gap(shop, shop.rig.gantry.head.frame)
    assert [call for _, call in missing] == ['self.port("frame", self.frame)', 'self.port("frame", self.head.frame)',
                                             'self.port("frame", self.gantry.frame)']


def test_the_long_form_through_an_unexported_level_is_refused_naming_the_one_level_form():
    class Long(Assembly):
        def build(self):
            self.gantry = Gantry()
            self.port("pen", self.gantry.head.pen)  # gantry exports pen, not head

    with pytest.raises(EncapsulationError) as err:
        Long().record()
    assert 'self.port("pen", self.gantry.pen)' in err.value.message, err.value.message
    assert "Long.build()" in err.value.message and err.value.message.endswith("(aicad help addressing)")


def test_the_long_form_of_an_unexported_part_names_each_export_then_the_one_level_form():
    class Long(Assembly):
        def build(self):
            self.gantry = Gantry()
            self.port("frame", self.gantry.head.frame)

    with pytest.raises(EncapsulationError) as err:
        Long().record()
    assert ('add self.port("frame", self.frame) in Head.build(), and self.port("frame", self.head.frame) in '
            'Gantry.build(), then self.port("frame", self.gantry.frame) in Long.build()') in err.value.message, \
        err.value.message


class Bank(Assembly):
    def build(self):
        from aicad import Pose

        self.posts = Block().at_each([Pose(x * mm, 0 * mm, 0 * mm) for x in (0, 20)])
        self.port("posts", self.posts)


class ClosedBank(Assembly):
    def build(self):
        from aicad import Pose

        self.posts = Block().at_each([Pose(x * mm, 0 * mm, 0 * mm) for x in (0, 20)])


def test_an_instance_of_an_exported_pattern_is_re_exported():
    class Top(Assembly):
        def build(self):
            self.bank = Bank()
            self.port("one", self.bank.posts[1])

    class Up(Assembly):
        def build(self):
            self.top = Top()
            self.port("one", self.top.one)

    up = Up().record()
    post = up.top.bank.posts[1]
    assert up.top.ports["one"].via is up.top.bank.ports["posts"]
    assert export_target(up.top.ports["one"]) is post and export_target(up.one) is post
    assert check_part(up.one, "x", None) is post and export_gap(up, post) == []


def test_an_instance_named_through_a_childs_pattern_export_is_re_exported_a_level_up():
    class Mid(Assembly):
        def build(self):
            self.bank = Bank()
            self.port("posts", self.bank.posts)

    class Deep(Assembly):
        def build(self):
            self.mid = Mid()
            self.port("one", self.mid.posts[1])

    class Long(Assembly):
        def build(self):
            self.mid = Mid()
            self.port("one", self.mid.bank.posts[1])

    deep = Deep().record()
    bank = deep.mid.bank
    assert export_target(deep.one) is bank.posts[1] and export_target(deep.mid.posts[0]) is bank.posts[0]
    with pytest.raises(EncapsulationError) as err:
        Long().record()
    assert 'forward its export instead: self.port("one", self.mid.posts[1]) in Long.build()' in err.value.message
    with pytest.raises(ModelError) as err:
        deep.mid.bank.posts[0].ports["top"][0]


def test_an_instance_of_an_unexported_pattern_names_the_pattern_to_export():
    class Top(Assembly):
        def build(self):
            self.bank = ClosedBank()
            self.port("one", self.bank.posts[0])

    with pytest.raises(EncapsulationError) as err:
        Top().record()
    assert 'add self.port("posts", self.posts) in ClosedBank.build()' in err.value.message, err.value.message
    assert export_hint([]) == ""


class ClosedHead(Assembly):
    """A pen on a lift it does not export."""

    def build(self):
        self.pen = Block()
        self.lift = mech.Slide(self.pen, along="+z", range=(0 * mm, 5 * mm))


def test_an_unexported_motion_at_a_child_names_the_line_and_the_class():
    class Up(Assembly):
        def build(self):
            self.head = ClosedHead()
            self.port("lift", self.head.lift)

    with pytest.raises(EncapsulationError) as err:
        Up().record()
    assert 'add self.port("travel", self.lift) in ClosedHead.build()' in err.value.message, err.value.message
    assert err.value.message.endswith("(aicad help addressing)")


def test_the_hint_names_the_class_whose_build_it_is():
    """A1 final fixes (carry-over 19): a subclass that only sets what its base builds (examples/plotter's PenAxis, a
    BeltAxis) has no build() of its own: each hint names the first class in its MRO that defines one."""

    class Tall(Head):
        style = "tall"

    class Taller(Tall):
        pass

    class ClosedTall(ClosedHead):
        pass

    class Rig(Assembly):
        def build(self):
            self.head = Taller()

    m = Rig().record()
    assert export_hint(export_gap(m, m.head.frame)) == 'add self.port("frame", self.frame) in Head.build()'

    class Up(Assembly):
        def build(self):
            self.head = ClosedTall()
            self.port("lift", self.head.lift)

    with pytest.raises(EncapsulationError) as err:
        Up().record()
    assert 'add self.port("travel", self.lift) in ClosedHead.build()' in err.value.message, err.value.message


@pytest.mark.parametrize("given", [{"load": "down"}, {"hardware": "M3"}])
def test_a_forwarded_part_or_motion_port_takes_no_hardware_or_load(given):
    class Forwarding(Assembly):
        def build(self):
            self.gantry = Gantry()
            self.port("pen", self.gantry.pen, **given)

    with pytest.raises(ModelError) as err:
        Forwarding().record()
    assert err.value.code == "bad-port" and "for the parent's checks only" in err.value.message


def test_only_the_unused_face_port_is_an_unused_port():
    class Spare(Assembly):
        def build(self):
            self.gantry = Gantry().at(100 * mm, 0 * mm, 0 * mm)
            self.block = Block().at(-50 * mm, 0 * mm, 0 * mm)

    result = build(Spare(), Profile(process="fdm", material="petg"))
    unused = sorted(d.path for d in result.diagnostics if d.code == "unused-port")
    assert unused == ["spare.block.top", "spare.gantry.head.frame.top", "spare.gantry.head.pen.top"], unused


def test_a_pattern_exported_under_its_own_name_inspects_as_the_pattern():
    """A1 after-probe 3: `self.port("rods", self.rods)` gives the port the pattern's own path, and `aicad inspect` of
    any path crashed (`KeyError: 'count'`): the index took the port first and then counted instances on it."""
    from aicad.actions import _tree_index
    from aicad.tree import part_tree

    bank = Bank()
    build(bank)
    tree = part_tree(bank)
    kind, node = _tree_index(tree)[f"{tree['path']}.posts"]
    assert kind == "pattern" and node["count"] == 2, (kind, node)


# Router probe stuck point 11: `aicad measure "bbox(x.tool)"` of an exported part was refused ("frame_of must be a
# datum, an origin or a face"). An export measures, inspects and renders as the part it exports.


@pytest.fixture(scope="module")
def machine():
    result = build(Machine(), Profile(process="fdm", material="petg"))
    assert result.ok, str(result)
    return result


def test_an_exported_part_measures_as_the_part_it_exports(machine):
    from aicad.kernel.measure_expr import measure

    for expr in ("bbox({})", "{}", "{}.volume", "{}.mass", "{}.bbox_center", "volume({})", "mass({})", "area({})"):
        exported, direct = measure(machine, expr.format("gantry.pen")), measure(machine, expr.format("gantry.head.pen"))
        assert "error" not in exported, exported
        assert exported["value"] == direct["value"] and exported["location"] == direct["location"], expr
        assert "as machine.gantry.head.pen, which it exports" in exported["note"], exported
    box = measure(machine, "bbox(gantry.pen)")["value"]
    assert [q["value"] for q in box["min"]] == [95.0, -5.0, 20.0]  # placed: gantry at x 100, head at z 20
    gap = measure(machine, "distance(gantry.pen, gantry.head.frame)")
    assert gap["value"]["value"] == 20.0, gap


def test_a_path_through_an_export_names_what_is_under_the_part(machine):
    from aicad.paths import resolve

    m = machine.built.part
    pen = m.gantry.head.pen
    assert resolve(m, "machine.gantry.pen.body") is pen.body
    assert resolve(m, "machine.gantry.pen.top") is pen.ports["top"]
    assert str(resolve(m, "machine.gantry.pen.body.top")) == "machine.gantry.head.pen.body.top"
    assert resolve(m, "machine.gantry.pen").kind == "part"  # the export itself is still the port


def test_an_exported_patterns_instance_is_indexed_through_the_export():
    from aicad.kernel.measure_expr import measure
    from aicad.paths import UnknownPathError, resolve

    class Mid(Assembly):
        def build(self):
            self.bank = Bank().at(0 * mm, 0 * mm, 5 * mm)
            self.port("posts", self.bank.posts)

    class Deep(Assembly):
        def build(self):
            self.mid = Mid()

    result = build(Deep())
    assert result.ok, str(result)
    deep = result.built.part
    assert export_target(resolve(deep, "deep.mid.posts[1]")) is deep.mid.bank.posts[1]
    with pytest.raises(UnknownPathError) as err:
        resolve(deep, "deep.mid.posts[2]")
    assert "deep.mid.posts has 2 instances (0-1)" in err.value.message
    one = measure(result, "bbox(mid.posts[1])")
    assert [q["value"] for q in one["value"]["min"]] == [15.0, -5.0, 5.0], one
    whole = measure(result, "bbox(mid.posts)")
    assert [q["value"] for q in whole["value"]["size"]] == [30.0, 10.0, 10.0], whole
    bare = measure(result, "mid.posts")
    assert bare["error"]["code"] == "not-measurable" and "deep.mid.posts[0]" in bare["error"]["message"], bare
    own = measure(result, "mid.bank.posts")  # a pattern exported under its own name: the pattern, not a frame
    assert "part pattern of 2 instances" in own["error"]["message"], own


def test_a_relative_path_out_of_range_keeps_the_reason_it_failed():
    """`mid.posts[2]` is tried as written, then under the root; the error says why the second try failed
    (`deep.mid.posts has 2 instances (0-1)`), not just that the first named nothing."""
    from aicad.kernel.measure_expr import measure
    from aicad.kernel.query import query, resolve_path
    from aicad.paths import UnknownPathError

    class Mid(Assembly):
        def build(self):
            self.bank = Bank().at(0 * mm, 0 * mm, 5 * mm)
            self.port("posts", self.bank.posts)

    class Deep(Assembly):
        def build(self):
            self.mid = Mid()

    result = build(Deep())
    assert result.ok, str(result)
    reason = "deep.mid.posts has 2 instances (0-1)"
    out = measure(result, "bbox(mid.posts[2])")
    assert out["error"]["code"] == "unknown-path" and reason in out["error"]["message"], out
    assert out["error"]["message"].startswith("mid.posts[2]: "), out  # still the path as the user wrote it
    assert measure(result, "bbox(deep.mid.posts[2])")["error"]["message"].count(reason) == 1
    asked = query(result, "mid.posts[2]")
    assert asked["error"]["code"] == "unknown-path" and reason in asked["error"]["message"], asked
    with pytest.raises(UnknownPathError) as err:
        resolve_path(result.built, "mid.posts[2]")
    assert reason in err.value.message and err.value.path == "mid.posts[2]"
    # a relative path that names nothing at all has no reason to keep
    none = measure(result, "bbox(mid.nope)")["error"]
    assert none["code"] == "unknown-path" and "instances" not in none["message"], none
    # a malformed path says where, in the text as written (not in the root-prefixed text of the second try)
    with pytest.raises(UnknownPathError) as err:
        resolve_path(result.built, "mid.posts[2")
    assert "(expected ']' at character 12)" in err.value.message


def test_a_motion_port_is_not_measurable_naming_a_part_it_moves(machine):
    from aicad.kernel.measure_expr import measure

    out = measure(machine, "bbox(gantry.lift)")
    assert out["error"] == {"code": "not-measurable", "column": 6, "message": (
        "machine.gantry.lift is a motion port: a motion has no body or frame to measure; measure a part it moves, "
        "as in bbox(machine.gantry.head.pen)")}, out


def test_an_export_inspects_and_renders_as_the_part_it_exports(machine):
    from aicad.actions import ACTIONS, run
    from aicad.kernel.query import part_node

    port = run(ACTIONS["inspect"], machine, {"path": "gantry.pen"})
    assert port["kind"] == "port" and "note" not in port["node"], port  # no frame_of refusal for a part port
    body = run(ACTIONS["inspect"], machine, {"path": "gantry.pen.body"})
    assert (body["kind"], body["path"]) == ("feature", "machine.gantry.head.pen.body"), body
    assert part_node(machine.built, "gantry.pen").part is machine.built.part.gantry.head.pen
    shown = run(ACTIONS["render"], machine, {"part": "gantry.pen", "views": ["iso"], "size": [160, 120],
                                             "highlight": None, "labels": False, "section": None,
                                             "print_pose": False})
    assert "error" not in shown and [v["view"] for v in shown["views"]] == ["iso"], shown.get("error")


def test_render_and_export_part_of_a_motion_port_name_the_part_it_moves(machine):
    """R1 final review, carry-over 18: `render --part` and `export --part` of a motion port said "is something other
    than a part, not a part of this build"; they name the part it moves, as `--highlight` does."""
    from aicad.actions import ACTIONS, run
    from aicad.kernel.export import export

    said = ("machine.gantry.lift: is a motion (a slide or a swing), not a part: give the part it moves, "
            "machine.gantry.head.pen")
    shown = run(ACTIONS["render"], machine, {"part": "gantry.lift", "views": ["iso"], "size": [160, 120],
                                             "highlight": None, "labels": False, "section": None,
                                             "print_pose": False})
    assert shown["error"] == {"code": "bad-target", "message": said}, shown
    out = export(machine, "stl", part="gantry.lift")
    assert out["error"] == {"code": "bad-export-args", "message": said}, out
    assert "error" not in run(ACTIONS["render"], machine, {"part": "machine.gantry.head.pen", "views": ["iso"],
                                                           "size": [160, 120], "highlight": None, "labels": False,
                                                           "section": None, "print_pose": False})


def test_help_addressing_says_an_export_measures_as_its_part():
    from aicad.help.pages import addressing_text

    text = " ".join(line.strip() for line in addressing_text().splitlines())
    assert "aicad measure, inspect, render --part and export --part read a part's export as the part" in text
    assert "bbox(x.tool)" in text and "A motion port has no body to measure" in text


# --- batch 10 (fuzz B4): an export's own fields never shadow what its part names -------------------------------------

SHADOWED = ("owner", "name", "ref", "via", "hardware", "face", "load", "own_load")  # a Port's fields ("kind" reserved)


def _sheet(port_name):
    class Sheet(Part):
        def build(self):
            self.body = Box(50 * mm, 50 * mm, 5 * mm).at(0 * mm, 0 * mm, -5 * mm)
            self.port(port_name, self.body.top)

    return Sheet


def _sheet_bed(port_name):
    class Bed(Assembly):
        def build(self):
            self.sheet = _sheet(port_name)()
            self.port("plate", self.sheet)

    return Bed


@pytest.mark.parametrize("name", SHADOWED)
def test_an_exported_parts_port_named_as_a_port_field_is_its_own(name):
    """`self.bed.plate.face` is the sheet's port `face`, as `self.bed.sheet.face` is (it was the export's own field,
    None); a name the part itself has (`owner`, `name`) reads as the part's, as it does on the part."""
    bed = _sheet_bed(name)().record()
    assert getattr(bed.plate, name) is getattr(bed.sheet, name)
    if name not in ("owner", "name"):
        assert getattr(bed.plate, name) is bed.sheet.ports[name]
    assert bed.plate.kind == "part" and export_target(bed.plate) is bed.sheet  # aicad still reads it as the export


def test_an_exported_nemas_face_is_its_face_port():
    from aicad.kits.mech import Nema

    class Drive(Assembly):
        def build(self):
            self.motor = Nema(17)
            self.port("motor_x", self.motor)

    drive = Drive().record()
    assert drive.motor_x.face is drive.motor.ports["face"] and drive.motor_x.face.hardware is not None


def test_covers_reads_a_face_port_named_face_through_an_export():
    """The covers twin: a face port `face` through the bed's export reads as the flat rig's."""
    from aicad import Datum

    class Tip(Part):
        def build(self):
            self.body = Box(2 * mm, 2 * mm, 5 * mm)
            self.point = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-z")
            self.port("tip", self.point)

    def rig(nested):
        class Rig(Assembly):
            def build(self):
                if nested:
                    self.bed = _sheet_bed("face")()
                else:
                    self.sheet = _sheet("face")()
                self.tip = Tip()
                self.x = mech.Slide(self.tip, along="+x", range=(-30 * mm, 30 * mm))
                self.y = mech.Slide(self.tip, along="+y", range=(-30 * mm, 30 * mm))

            def checks(self):
                area = self.bed.plate.face if nested else self.sheet.face
                yield mech.covers_ok(self.tip.tip, area, by=[self.x, self.y])

        return Rig()

    flat, nested = ([c for c in build(rig(n)).checks if c.name.startswith("covers")] for n in (False, True))
    assert len(flat) == 1 and len(nested) == 1, (flat, nested)
    assert nested[0].status == flat[0].status and nested[0].measured == flat[0].measured
    assert nested[0].message.replace("bed.sheet.face", "sheet.face") == flat[0].message
