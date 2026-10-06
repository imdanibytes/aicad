"""`Part.follows(spec, **roles)` (M2e Task 2): the roles a part binds to a spec card are checked as they are recorded
(`bad-follows`, at the `follows()` line) and written to the tree. Running the rules is Task 3. M2e card gaps: an
assembly binds a direct child's `Holes` feature for a pattern role, as it binds the child's hole-pattern port (A4),
and a port bound to a role of any `follows()` counts as used (`unused-port`, A2)."""
from dataclasses import dataclass
from pathlib import Path
from typing import ClassVar

import pytest

from aicad import Assembly, Box, Holes, Part, build, mm
from aicad.cards import Role, Source, Sourced, Spec
from aicad.core.part import Follows
from aicad.errors import AicadError

HERE = str(Path(__file__).resolve())
S = Source("Toy standard", "table 1", "standard")


def line_of(marker: str) -> int:
    for i, line in enumerate(Path(HERE).read_text().splitlines(), start=1):
        if marker in line and "line_of(" not in line:
            return i
    raise AssertionError(marker)


@dataclass(frozen=True)
class Toy(Spec):
    card: ClassVar[str] = "toycard"
    roles: ClassVar[tuple[Role, ...]] = (
        Role("pad", "face", "the face the pattern sits on"),
        Role("holes", "pattern", "the four mounting holes"),
        Role("stem", "part", "the stem part", optional=True),
        Role("rib", "feature", "a stiffening rib", optional=True),
    )

    pitch: Sourced = Sourced(75, "length", source=S)


TOY = Toy("T 75")


class Plate(Part):
    """A plate with four holes; `bind` is a callable `(self) -> None` the test installs (default: a good binding)."""

    def build(self):
        self.base = Box(100 * mm, 100 * mm, 5 * mm)
        self.holes = Holes(4 * mm, at=[(-37.5 * mm, -37.5 * mm), (37.5 * mm, 37.5 * mm)]).through(self.base.top)
        self.port("mount", self.holes)
        self.port("top", self.base.top)
        self.bind()

    def bind(self):
        self.follows(TOY, pad=self.base.top, holes=self.holes)  # marker: good follows


def plate(bind=None) -> Part:
    return type("Plate", (Plate,), {"bind": bind})() if bind else Plate()


def refusal(part) -> AicadError:
    with pytest.raises(AicadError) as info:
        part.record()
    return info.value


def only_error(part):
    errors = [d for d in build(part).diagnostics if d.level == "error"]
    assert len(errors) == 1, errors
    return errors[0]


def test_a_correct_binding_records_one_follows_and_the_tree_has_the_paths():
    result = build(Plate())
    assert not [d for d in result.diagnostics if d.level == "error"]
    part = Plate()
    [rec] = part.follows_records
    assert isinstance(rec, Follows)
    assert rec.spec == TOY and rec.roles["pad"].role == "top" and rec.roles["holes"] is part.holes
    assert rec.source == f"{HERE}:{line_of('marker: good follows')}"
    assert result.tree["follows"] == [{
        "card": "toycard", "spec": "toycard T 75", "roles": {"pad": "plate.base.top", "holes": "plate.holes"},
        "source": f"{HERE}:{line_of('marker: good follows')}",
    }]


def test_follows_returns_the_record():
    got = []

    def bind(self):
        got.append(self.follows(TOY, pad=self.base.top, holes=self.holes))

    plate(bind).record()
    assert isinstance(got[0], Follows) and got[0].spec == TOY


def test_the_records_are_a_copy_and_reset_on_a_rebuild():
    part = Plate()
    records = part.follows_records
    records.clear()
    assert len(part.follows_records) == 1
    part._reset()
    assert part.__dict__["_follows"] == []
    assert len(part.follows_records) == 1  # recorded again, not doubled


def test_a_part_without_follows_has_no_follows_key():
    class Bare(Part):
        def build(self):
            self.base = Box(10 * mm, 10 * mm, 5 * mm)

    assert "follows" not in build(Bare()).tree
    assert Bare().follows_records == []


def test_two_follows_calls_record_two_entries():
    def bind(self):
        self.follows(TOY, pad=self.base.top, holes=self.holes)
        self.follows(Toy("T 50"), pad=self.base.top, holes=self.holes)

    result = build(plate(bind))
    assert [f["spec"] for f in result.tree["follows"]] == ["toycard T 75", "toycard T 50"]


def test_an_optional_role_binds_a_feature():
    def bind(self):
        self.rib = Box(5 * mm, 5 * mm, 5 * mm).on(self.base.top)
        self.follows(TOY, pad=self.base.top, holes=self.holes, rib=self.rib)

    result = build(plate(bind))
    assert result.tree["follows"][0]["roles"]["rib"] == "plate.rib"


def test_a_pattern_role_takes_one_hole_of_a_pattern_and_a_pattern_port():
    class Posts(Part):
        def build(self):
            self.base = Box(100 * mm, 100 * mm, 5 * mm)
            self.holes = Holes(4 * mm).through([self.base.top, self.base.bottom])
            self.port("mount", self.holes)
            self.follows(Toy("a"), pad=self.base.top, holes=self.holes[1])
            self.follows(Toy("b"), pad=self.base.top, holes=self.ports["mount"])

    result = build(Posts())
    assert not [d for d in result.diagnostics if d.level == "error"]
    assert [f["roles"]["holes"] for f in result.tree["follows"]] == ["posts.holes[1]", "posts.mount"]


def test_a_face_role_takes_a_face_port():
    def bind(self):
        self.follows(TOY, pad=self.ports["top"], holes=self.ports["mount"])

    result = build(plate(bind))
    assert result.tree["follows"][0]["roles"] == {"pad": "plate.top", "holes": "plate.mount"}


def test_follows_outside_build_is_bad_follows():
    part = Plate()
    part.record()
    with pytest.raises(AicadError) as info:
        part.follows(TOY, pad=part.base.top, holes=part.holes)  # marker: outside build
    err = info.value
    assert err.code == "bad-follows" and "build()" in err.message
    assert err.source == f"{HERE}:{line_of('marker: outside build')}"


def test_a_spec_that_is_not_a_spec_is_bad_follows():
    def bind(self):
        self.follows("toycard", pad=self.base.top, holes=self.holes)  # marker: not a spec

    err = refusal(plate(bind))
    assert err.code == "bad-follows" and "Spec" in err.message
    assert err.source == f"{HERE}:{line_of('marker: not a spec')}"


def test_an_unknown_role_names_the_close_matches():
    def bind(self):
        self.follows(TOY, pad=self.base.top, holez=self.holes)  # marker: unknown role

    d = only_error(plate(bind))
    assert d.code == "bad-follows"
    assert "'holez'" in d.message and "holes" in d.message and "toycard T 75" in d.message
    assert d.source == f"{HERE}:{line_of('marker: unknown role')}"


def test_a_wrong_kind_is_bad_follows_naming_the_kind():
    def bind(self):
        self.follows(TOY, pad=self.holes, holes=self.holes)  # marker: wrong kind

    d = only_error(plate(bind))
    assert d.code == "bad-follows" and "role 'pad'" in d.message and "face" in d.message
    assert d.source == f"{HERE}:{line_of('marker: wrong kind')}"


@pytest.mark.parametrize("role, wrong", [
    ("pad", lambda self: "top"), ("holes", lambda self: self.base.top), ("stem", lambda self: self.base),
    ("rib", lambda self: self.base.top),
])
def test_each_kind_refuses_the_wrong_thing(role, wrong):
    def bind(self):
        roles = {"pad": self.base.top, "holes": self.holes}
        roles[role] = wrong(self)
        self.follows(TOY, **roles)

    assert refusal(plate(bind)).code == "bad-follows"


def test_a_face_port_is_not_a_pattern_and_a_pattern_port_is_not_a_face():
    def swapped(self):
        self.follows(TOY, pad=self.ports["mount"], holes=self.ports["top"])

    assert refusal(plate(swapped)).code == "bad-follows"


def test_a_ref_of_another_part_is_bad_follows():
    class Other(Plate):
        pass

    other = Other()
    other.record()

    def bind(self):
        self.follows(TOY, pad=other.base.top, holes=self.holes)  # marker: foreign ref

    d = only_error(plate(bind))
    assert d.code == "bad-follows" and "other.base.top" in d.message and "belongs to other, not plate" in d.message
    assert d.source == f"{HERE}:{line_of('marker: foreign ref')}"


def test_an_unassigned_feature_is_bad_follows():
    def bind(self):
        loose = Box(5 * mm, 5 * mm, 5 * mm)
        self.follows(TOY, pad=self.base.top, holes=self.holes, rib=loose)

    assert refusal(plate(bind)).code == "bad-follows"


def test_a_missing_required_role_names_the_role_and_its_doc():
    def bind(self):
        self.follows(TOY, pad=self.base.top)  # marker: missing role

    d = only_error(plate(bind))
    assert d.code == "bad-follows" and "holes" in d.message and "the four mounting holes" in d.message
    assert "toycard T 75" in d.message
    assert d.source == f"{HERE}:{line_of('marker: missing role')}"


def test_an_optional_role_may_stay_unbound():
    assert not [d for d in build(Plate()).diagnostics if d.level == "error"]


class Mount(Part):
    def build(self):
        self.base = Box(100 * mm, 100 * mm, 5 * mm)
        self.holes = Holes(4 * mm).through(self.base.top)
        self.port("top", self.base.top)
        self.port("pattern", self.holes)


class Rack(Assembly):
    mode = "port"

    def build(self):
        self.mount = Mount()
        self.port("up", self.mount.top)
        getattr(self, f"bind_{self.mode}")()

    def bind_port(self):
        self.follows(TOY, pad=self.mount.top, holes=self.mount.pattern, stem=self.mount)  # marker: assembly good

    def bind_own(self):
        self.follows(TOY, pad=self.ports["up"], holes=self.mount.pattern)

    def bind_face(self):
        self.follows(TOY, pad=self.mount.base.top, holes=self.mount.pattern)  # marker: assembly child face

    def bind_part(self):
        self.follows(TOY, pad=self.mount.top, holes=self.mount.pattern, stem=Mount())  # marker: assembly stranger


def rack(mode: str) -> Assembly:
    return type("Rack", (Rack,), {"mode": mode})()


def test_an_assembly_binds_a_childs_ports_and_the_child():
    result = build(rack("port"))
    assert not [d for d in result.diagnostics if d.level == "error"]
    [f] = result.tree["follows"]
    assert f["roles"] == {"pad": "rack.mount.top", "holes": "rack.mount.pattern", "stem": "rack.mount"}
    assert f["source"] == f"{HERE}:{line_of('marker: assembly good')}"


def test_an_assembly_binds_its_own_port():
    result = build(rack("own"))
    assert result.tree["follows"][0]["roles"]["pad"] == "rack.up"


def test_an_assembly_may_not_bind_a_childs_face_ref():
    err = refusal(rack("face"))
    assert err.code == "bad-follows" and "rack.mount.base.top" in err.message and "ports (top, pattern)" in err.message
    assert "its Holes feature for a pattern role" in err.message
    assert err.source == f"{HERE}:{line_of('marker: assembly child face')}"


def test_an_assembly_may_not_bind_a_part_that_is_not_its_child():
    d = only_error(rack("part"))
    assert d.code == "bad-follows" and "stem" in d.message
    assert d.source == f"{HERE}:{line_of('marker: assembly stranger')}"


def test_a_part_role_may_be_the_part_itself():
    def bind(self):
        self.follows(TOY, pad=self.base.top, holes=self.holes, stem=self)

    assert not [d for d in build(plate(bind)).diagnostics if d.level == "error"]


def test_bad_follows_is_a_stopping_code_the_spec_lists():
    from aicad.diagnostics import STOPPING
    assert "bad-follows" in STOPPING


def test_a_follows_record_is_hashable_with_identity_semantics():
    [a] = Plate().follows_records
    [b] = Plate().follows_records
    assert hash(a) == hash(a) and {a: 1}[a] == 1
    assert a != b and len({a, b}) == 2


def test_a_parent_cannot_call_follows_on_its_child():
    class Outer(Assembly):
        def build(self):
            self.mount = Mount()
            self.mount.follows(TOY, pad=self.mount.top, holes=self.mount.pattern)  # marker: parent calls child

    err = refusal(Outer())
    assert err.code == "bad-follows" and "build()" in err.message
    assert err.source == f"{HERE}:{line_of('marker: parent calls child')}"


class Bay(Assembly):
    def build(self):
        self.mount = Mount()
        self.port("pattern", self.mount.pattern)


class Cabinet(Assembly):
    def build(self):
        self.bay = Bay()
        self.follows(TOY, pad=self.bay.mount.top, holes=self.bay.pattern)  # marker: grandchild port


def test_an_assembly_may_not_bind_a_grandchilds_port():
    d = only_error(Cabinet())
    assert d.code == "bad-follows" and "cabinet.bay.mount.top" in d.message
    assert d.source == f"{HERE}:{line_of('marker: grandchild port')}"


def test_an_assembly_may_not_bind_a_childs_feature():
    class Shelf(Assembly):
        def build(self):
            self.mount = Mount()
            self.follows(TOY, pad=self.mount.top, holes=self.mount.pattern, rib=self.mount.holes)  # marker: child feature

    d = only_error(Shelf())
    assert d.code == "bad-follows" and "shelf.mount" in d.message and "role 'rib'" in d.message
    assert d.source == f"{HERE}:{line_of('marker: child feature')}"


def test_a_plain_part_is_refused_a_stranger_part_for_a_part_role():
    other = Plate()

    def bind(self):
        self.follows(TOY, pad=self.base.top, holes=self.holes, stem=other)  # marker: stranger part

    d = only_error(plate(bind))
    assert d.code == "bad-follows" and "role 'stem'" in d.message
    assert d.source == f"{HERE}:{line_of('marker: stranger part')}"


@dataclass(frozen=True)
class Either(Spec):
    card: ClassVar[str] = "eithercard"
    roles: ClassVar[tuple[Role, ...]] = (Role("seat", "face or part", "a seat face, or the part on it"),)


@pytest.mark.parametrize("seat", [lambda self: self.base.top, lambda self: self.ports["top"], lambda self: self])
def test_a_role_of_two_kinds_takes_either(seat):
    # M2e Task 8: "face or part", as the cells card's contacts
    def bind(self):
        self.follows(Either("E"), seat=seat(self))

    assert plate(bind).record().follows_records[0].roles["seat"] is not None


def test_a_role_of_two_kinds_refuses_anything_else_naming_both():
    def bind(self):
        self.follows(Either("E"), seat=self.holes)

    error = refusal(plate(bind))
    assert error.code == "bad-follows" and "is a face or part role and takes a face (self.base.top) or a face port; " \
        "or a part: this one, or a child of this assembly, got" in error.message


# --- M2e card gaps A4: an assembly binds a child's Holes feature for a pattern role ------------------------------


class Patterned(Part):
    """Holes through the top and the bottom: a pattern of two instances."""

    def build(self):
        self.base = Box(100 * mm, 100 * mm, 5 * mm)
        self.holes = Holes(4 * mm).through([self.base.top, self.base.bottom])
        self.port("top", self.base.top)


def test_an_assembly_binds_a_childs_holes_feature_for_a_pattern_role():
    class Bench(Assembly):
        def build(self):
            self.mount = Mount()
            self.posts = Patterned()
            self.follows(Toy("a"), pad=self.mount.top, holes=self.mount.holes)  # marker: child holes
            self.follows(Toy("b"), pad=self.posts.top, holes=self.posts.holes[1])

    result = build(Bench())
    assert not [d for d in result.diagnostics if d.level == "error"], result.diagnostics
    assert [f["roles"]["holes"] for f in result.tree["follows"]] == ["bench.mount.holes", "bench.posts.holes[1]"]


def test_an_assembly_may_not_bind_a_grandchilds_holes():
    class Hall(Assembly):
        def build(self):
            self.bay = Bay()
            self.side = Mount()
            self.follows(TOY, pad=self.side.top, holes=self.bay.mount.holes)  # marker: grandchild holes

    d = only_error(Hall())
    assert d.code == "bad-follows" and "belongs to hall.bay.mount" in d.message and "role 'holes'" in d.message
    assert d.source == f"{HERE}:{line_of('marker: grandchild holes')}"


def test_a_childs_holes_measure_as_its_hole_pattern_port_does():
    """The wood_screws card's rules (the seat left unbound, so no countersink) read a child's Holes bound directly
    exactly as they read its hole-pattern port."""
    from aicad import Extrude, Sketch, clearance, inch
    from aicad.cards import wood_screws

    spec = wood_screws.screw(8, 2 * inch)
    at = [(-30 * mm, 0 * mm), (30 * mm, 0 * mm)]

    class Side(Part):
        def build(self):
            self.board = Extrude(Sketch.rect(100 * mm, 60 * mm), 19 * mm)
            self.holes = Holes(clearance(spec.screw), at=at).through(self.board.end)
            self.port("screws", self.holes)

    class Post(Part):
        def build(self):
            self.board = Extrude(Sketch.rect(100 * mm, 60 * mm), 38 * mm)
            self.leads = Holes(spec.pilot("softwood"), 32 * mm, at=at).through(self.board.end)
            self.port("pilots", self.leads)

    class Joint(Assembly):
        by_port = False

        def build(self):
            self.post = Post()
            self.side = Side().at(0 * mm, 0 * mm, 38 * mm)
            if self.by_port:
                self.follows(spec, clearance_hole=self.side.ports["screws"], pilot_hole=self.post.ports["pilots"],
                             holding_piece=self.post)
            else:
                self.follows(spec, clearance_hole=self.side.holes, pilot_hole=self.post.leads,
                             holding_piece=self.post)

    def checks(joint):
        result = build(joint)
        assert result.ok, result.diagnostics
        return {c.name.split(": ", 1)[1]: (c.passed, c.measured) for c in result.checks if c.code == "follows-rule"}

    by_holes = checks(Joint())
    assert len(by_holes) == 3 and all(passed for passed, _ in by_holes.values()), by_holes
    assert by_holes == checks(type("Joint", (Joint,), {"by_port": True})())


# --- M2e card gaps A2: a port bound only by follows() is used -------------------------------------------------------


def unused_ports(part) -> list[str]:
    return sorted(d.path for d in build(part).diagnostics if d.code == "unused-port")


class Bench(Assembly):
    bind = True

    def build(self):
        self.mount = Mount()
        if self.bind:
            self.follows(TOY, pad=self.mount.top, holes=self.mount.pattern)


def test_a_port_bound_only_by_follows_is_not_an_unused_port():
    assert unused_ports(type("Bench", (Bench,), {"bind": False})()) == ["bench.mount.pattern", "bench.mount.top"]
    assert unused_ports(Bench()) == []


def test_a_childs_own_follows_uses_its_ports():
    class SelfBound(Mount):
        def build(self):
            super().build()
            self.port("spare", self.base.bottom)
            self.follows(TOY, pad=self.ports["top"], holes=self.ports["pattern"])

    class Shelf(Assembly):
        def build(self):
            self.mount = SelfBound()

    assert unused_ports(Shelf()) == ["shelf.mount.spare"]  # the port no follows() binds is still reported
