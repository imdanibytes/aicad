"""Cast and mould findings grouped by subject (findings and allows round two, W3 §2): the features, with their pattern
instance, behind a finding's faces, not the line that made them, so lugs made in one loop give one finding each and an
allow on one lug covers its own (#65.2, #55.1); and a face no tag names is named by the features beside it (#47.3)."""
from types import SimpleNamespace

from aicad import Box, Extrude, Fillet, Part, Pose, Sketch, build, deg, mm
from aicad.kernel.lint_common import _face_names, subject_key
from aicad.profile import Profile
from aicad.refs.tags import Tag

CAST = Profile(process="cast", material="grey_iron")
MOULD = Profile(process="mould", material="abs")


class Lugs(Part):
    """A drafted plate with two drafted lugs on it, both made at one line in a loop: a sharp inside corner round each
    lug's foot."""

    def build(self):
        self.plate = Extrude(Sketch.rect(80 * mm, 40 * mm), 10 * mm, taper=2 * deg)
        for i, x in enumerate((-20, 20)):
            setattr(self, f"lug_{i + 1}", Extrude(Sketch.rect(10 * mm, 10 * mm).at(x * mm, 0 * mm, 10 * mm), 8 * mm,
                                                  taper=2 * deg))


class AllowOne(Lugs):
    def build(self):
        super().build()
        self.allow("cast-inside-corner", on=self.lug_1, with_=self.plate, reason="the core box rounds it")


class AllowBoth(Lugs):
    def build(self):
        super().build()
        self.allow("cast-inside-corner", on=[self.lug_1, self.lug_2], with_=self.plate, reason="the core box rounds them")


class Bosses(Part):
    """A drafted plate with a pattern of three square bosses on it: one finding per instance."""

    def build(self):
        self.plate = Extrude(Sketch.rect(90 * mm, 40 * mm), 10 * mm, taper=2 * deg)
        self.bosses = Box(8 * mm, 8 * mm, 8 * mm).at_each([Pose(x * mm, 0 * mm, 9 * mm) for x in (-30, 0, 30)])


def _corners(part, profile=CAST, code="cast-inside-corner"):
    return [d for d in build(part, profile).diagnostics if d.code == code]


def test_two_features_made_at_one_line_give_a_finding_each():
    found = _corners(Lugs())
    assert sorted(d.subject for d in found) == [("lug_1", "plate"), ("lug_2", "plate")], [d.message for d in found]
    assert all("(4 corners)" in d.message for d in found)
    assert {d.source for d in found} and len({d.source for d in found}) == 1  # one line, two findings


def test_an_allow_on_one_lug_covers_that_lugs_finding_only():
    found = _corners(AllowOne())
    covered = {d.subject: d.suppressed_reason is not None for d in found}
    assert covered == {("lug_1", "plate"): True, ("lug_2", "plate"): False}
    assert all(d.suppressed_reason is not None for d in _corners(AllowBoth()))


def test_a_patterns_instances_give_a_finding_each():
    found = _corners(Bosses())
    subjects = sorted(d.subject for d in found)
    assert subjects == [("bosses[0]", "plate"), ("bosses[1]", "plate"), ("bosses[2]", "plate")], subjects

    class OneAllowed(Bosses):
        def build(self):
            super().build()
            self.allow("cast-inside-corner", on=self.bosses[1], with_=self.plate, reason="the pattern maker rounds it")

    covered = {d.subject: d.suppressed_reason is not None for d in _corners(OneAllowed())}
    assert covered == {("bosses[0]", "plate"): False, ("bosses[1]", "plate"): True, ("bosses[2]", "plate"): False}


def test_filleting_one_lug_leaves_the_others_finding():
    class OneFilleted(Lugs):
        def build(self):
            super().build()
            self.root = Fillet(4 * mm, edges_between=(self.lug_1.side, self.plate.end))

    found = _corners(OneFilleted())
    assert [d.subject for d in found] == [("lug_2", "plate")], [d.message for d in found]


def test_the_mould_lints_group_by_subject_too():
    found = _corners(Lugs(), MOULD, "mould-inside-corner")
    assert sorted(d.subject for d in found) == [("lug_1", "plate"), ("lug_2", "plate")], [d.message for d in found]


def test_subject_key_reads_features_and_instances():
    from aicad.core.part_class import FlagSets

    a, b = Tag("boss", "side", index=0), Tag("boss", "end", index=0)
    assert subject_key({a}) == subject_key({b}) == subject_key({a, b})  # roles of one instance: one subject
    assert subject_key({a}) != subject_key({Tag("boss", "side", index=1)})
    assert subject_key({FlagSets(frozenset({a}), frozenset({Tag("cut", "wall")}))}) == subject_key(
        {a, Tag("cut", "wall")})


def test_a_face_no_tag_names_is_named_by_its_features_beside_it():
    """#47.3: a face whose tags were lost read as "a face"; it reads as the features of the faces beside it."""
    from aicad.kernel.evaluate import evaluate
    from aicad.kernel.faces import FaceKey
    from aicad.refs.tags import TagTable

    node = evaluate(Lugs())
    table = node.local_body.table
    [top] = [k for k, tags in table.faces.items() if any(t.feature.name == "lug_1" and t.role == "end" for t in tags)]
    stripped = TagTable({k: (frozenset() if k == top else v) for k, v in table.faces.items()})
    fake = SimpleNamespace(local_body=SimpleNamespace(table=stripped, shape=node.local_body.shape))
    names = _face_names(fake)
    assert names(top.face) == "lugs.lug_1's face", names(top.face)
    assert names(next(k.face for k in table.faces if k != top and table.faces[k])) != "lugs.lug_1's face"
    assert FaceKey(top.face) == top
