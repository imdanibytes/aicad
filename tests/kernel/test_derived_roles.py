"""`DERIVED_ROLES` (kernel/ops.py) is the one place that says which faces
are derived: made by an op from other faces, with no primitive nominal
frame of their own (spec §5.2). Every role any op produces must be either a
primitive's role (`Box.ROLES`, `Cylinder.ROLES`) or registered there."""
import inspect

import pytest

from aicad.core.features import Box, Chamfer, Cylinder, Fillet, HelicalSweep, Holes, Shell
from aicad.core.part import Part
from aicad.core.units import mm
from aicad.core.spine import Spine
from aicad.kernel import blend_ops, faceops, helix, op_guards, ops, spines, sweeps
from aicad.kernel.evaluate import evaluate
from aicad.kernel.feature_apply import _is_derived
from aicad.kernel.faces import edges_of_keys
from aicad.kernel.frames import WORLD, Frame, face_frame, mate_transform
from aicad.kernel.ops import DERIVED_ROLES, compound, cylinder, extrude, extrude_cut, fuse, holes, moved
from aicad.kernel.blend_ops import chamfer, fillet, shell
from aicad.kernel.op_guards import box, cut
from aicad.kernel.sketch import sketch_face
from aicad.refs.tags import Tag

PRIMITIVE_ROLES = {
    "box": set(Box.ROLES), "cylinder": set(Cylinder.ROLES), "extrude": {"start", "end", "side"},
    "tapered_prism": {"start", "end", "side"}, "revolve": {"start", "end", "side"}, "loft": {"start", "end", "side"},
    "twisted_prism": {"start", "end", "side"}, "sweep": {"start", "end", "side"},
}


def _roles(shape, feature):
    """Roles of the tags `feature` put on `shape`'s faces or in its history."""
    tags = shape.table.all_tags() | set(shape.table.last_change)
    return {t.role for t in tags if t.feature == feature}


def _every_op():
    """(op name, feature, result) for one run of every public op."""
    base = box("box", 30, 20, 10)
    top = base.ref("box", "top").one().face
    runs = [("box", "box", base)]
    runs.append(("cylinder", "cylinder", cylinder("cylinder", 2, 5)))
    runs.append(("holes", "holes", holes(base, face_frame(top), 1.5, [(0, 0), (5, 0)], "holes")))
    runs.append(("holes", "blind", holes(base, face_frame(top), 1.5, [(0, 0)], "blind", depth=4)))
    runs.append(("fillet", "fillet", fillet(base, edges_of_keys(base.ref("box", "top")), 1, "fillet")))
    runs.append(("chamfer", "chamfer", chamfer(base, edges_of_keys(base.ref("box", "top")), 1, "chamfer")))
    runs.append(("shell", "shell", shell(base, base.ref("box", "top"), 1, "shell")))
    runs.append(("cut", "cut", cut(base, box("tool", 5, 5, 20, at=(-1, -1, -5)), "cut")))
    notch = box("block", 5, 5, 20, at=(-1, -1, -5))
    runs.append(("cut_body", "cut_body", ops.cut_body(base, notch, Tag("cut_body", "cut_by", key="block"))))
    runs.append(("fuse", "fuse", fuse(base, box("other", 5, 5, 5, at=(0, 0, 10)), "fuse")))
    runs.append(("compound", "compound", compound([base, box("far", 1, 1, 1, at=(50, 0, 0))])))
    runs.append(("moved", "moved", moved(base, _shift())))
    runs.append(("extrude", "extrude", extrude("extrude", sketch_face("rect", {"du": 4, "dv": 3}, WORLD), 5)))
    runs.append(("extrude", "post", extrude("post", sketch_face("circle", {"r": 2}, WORLD), 5, index=1)))
    pocket = sketch_face("slot", {"length": 8, "width": 4}, face_frame(top))
    runs.append(("extrude_cut", "extrude_cut", extrude_cut(base, pocket, 3, "extrude_cut")))
    runs.append(("extrude_cut", "through", extrude_cut(base, pocket, None, "through")))
    runs.append(("tapered_prism", "tapered", sweeps.tapered_prism("tapered", sketch_face("rect", {"du": 4, "dv": 3}, WORLD), 5, 5)))
    profile = sketch_face("polygon", {"points": [(0, 0), (4, 0), (4, 5), (0, 5)]}, Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)))
    runs.append(("revolve", "turned", sweeps.revolve("turned", profile, "v", 360)))
    runs.append(("revolve", "quarter", sweeps.revolve("quarter", profile, "v", 90)))
    groove = sketch_face("polygon", {"points": [(-3, -5), (3, -5), (3, -2), (-3, -2)]}, Frame((15.0, 0.0, 10.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)))
    runs.append(("revolve_cut", "groove", ops.revolve_cut(base, groove, "u", 90, "groove")))
    sections = [sketch_face("rect", {"du": 6, "dv": 6}, WORLD), sketch_face("rect", {"du": 3, "dv": 3}, Frame((0.0, 0.0, 5.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))]
    runs.append(("loft", "keyed", sweeps.loft("keyed", sections, True, keyed=True)))
    mixed = [sections[0], sketch_face("circle", {"r": 2}, Frame((0.0, 0.0, 5.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))]
    runs.append(("loft", "mixed", sweeps.loft("mixed", mixed, False, keyed=False)))
    funnel = [sketch_face("rect", {"du": 8, "dv": 8}, face_frame(top)),
              sketch_face("rect", {"du": 4, "dv": 4}, face_frame(top).moved_along(-4))]
    runs.append(("loft_cut", "funnel", ops.loft_cut(base, funnel, False, "funnel", keyed=True)))
    side = [("box.right", base.ref("box", "right"))]
    runs.append(("split", "split", faceops.split_faces(base, side, Frame((0.0, 0.0, 4.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), "split")))
    runs.append(("draft", "draft", faceops.draft(base, side, 3, Frame((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)), "draft")))
    runs.append(("twisted_prism", "twisted", sweeps.twisted_prism("twisted", sketch_face("rect", {"du": 4, "dv": 3}, WORLD), 5, 30)))
    tooth = sketch_face("rect", {"du": 1, "dv": 0.5}, helix.meridian(WORLD).placed((5.0, 0.0)))
    runs.append(("helical", "thread", helix.swept_tool("thread", tooth, WORLD, 2.0, True, 0.0, 5.0, per_turn=True)))
    line = Spine.lines([(0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 8 * mm)])
    rod = sweeps.sweep("rod", spines.wire(line), [(0.0, sketch_face("circle", {"r": 2}, WORLD))], closed=False,
                       keyed=False)
    runs.append(("sweep", "rod", rod))
    across = Frame((-20.0, 0.0, 10.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), (1.0, 0.0, 0.0))
    rail = Spine.lines([(-20 * mm, 0 * mm, 10 * mm), (50 * mm, 0 * mm, 10 * mm)])
    tool = sweeps.sweep("gutter", spines.wire(rail), [(0.0, sketch_face("circle", {"r": 2}, across))], closed=False,
                        keyed=False)
    runs.append(("sweep_cut", "gutter", ops.sweep_cut(base, tool, "gutter")))
    return runs


def _shift():
    return mate_transform(Frame((1.0, 2.0, 3.0), (-1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0)), WORLD)


# the public ops of `faceops`, run under the role registry's names
FACEOPS_NAMES = {"split_faces": "split", "draft": "draft"}
# the public op of `helix`, by its registry name (G2a); its other public functions make no faces of their own:
# curves, frames and numbers, and `join`, which joins `swept_tool`'s tool to a body as `fuse` and `cut` do
HELIX_NAMES = {"swept_tool": "helical"}
# the public functions of `sweeps` that make no faces of their own: a sketch face scaled in place (a guide's station), its
# outline's points
SWEEP_HELPERS = {"scaled_section", "outline"}
# what ops are made with, not ops
OP_HELPERS = {"cut_holes", "kernel_errors", "kernel_faults_of", "merge_faces", "shape_or_raise", "tagged_tool",
              "trial_tools"}
HELIX_HELPERS = {"helix_wire", "straight_wire", "meridian", "profile_area", "pappus", "axial_range", "join"}


def test_every_public_op_is_exercised():
    public = {
        {**FACEOPS_NAMES, **HELIX_NAMES}.get(name, name) for module in (ops, op_guards, blend_ops, sweeps, faceops, helix)
        for name, fn in inspect.getmembers(module, inspect.isfunction)
        if fn.__module__ == module.__name__ and not name.startswith("_")
        and not (module is helix and name in HELIX_HELPERS) and not (module is sweeps and name in SWEEP_HELPERS)
        and not (module in (ops, op_guards) and name in OP_HELPERS)
    }
    assert public == {name for name, _, _ in _every_op()}


def test_every_role_an_op_produces_is_primitive_or_registered_as_derived():
    for name, feature, result in _every_op():
        produced = _roles(result, feature)
        if name in PRIMITIVE_ROLES:
            assert produced <= PRIMITIVE_ROLES[name], name
        elif name in DERIVED_ROLES:
            assert produced and produced <= DERIVED_ROLES[name], name
        else:  # cut, fuse, compound, moved carry tags; they never make roles of their own
            assert produced == set(), name


def test_primitive_and_derived_registries_are_disjoint():
    assert set(PRIMITIVE_ROLES).isdisjoint(DERIVED_ROLES)
    assert all(isinstance(roles, frozenset) for roles in DERIVED_ROLES.values())


def test_feature_roles_are_registered():
    """Each derived feature's own roles (`holes.wall`, `hollow.rim`, ...) and
    the ones its methods name (`round.between` -> face, `hollow.inner`)."""
    assert set(Holes.ROLES) <= DERIVED_ROLES["holes"]
    assert set(Fillet.ROLES) | {"face"} <= DERIVED_ROLES["fillet"]
    assert set(Chamfer.ROLES) | {"face"} <= DERIVED_ROLES["chamfer"]
    assert set(Shell.ROLES) | {"inner"} <= DERIVED_ROLES["shell"]
    assert set(HelicalSweep.ROLES) == DERIVED_ROLES["helical"]


class Everything(Part):
    def build(self):
        self.base = Box(40 * mm, 30 * mm, 20 * mm)
        self.peg = Cylinder(3 * mm, 5 * mm).on(self.base.top, offset=(10 * mm, 0 * mm))
        self.hole = Holes(3 * mm, at=[(-10 * mm, 0 * mm)]).through(self.base.top)
        self.round = Fillet(3 * mm, edges_between=(self.base.front, self.base.top))
        self.bevel = Chamfer(2 * mm, edges_between=(self.base.back, self.base.top))
        self.hollow = Shell(self.base.bottom, 1 * mm)


def test_is_derived_follows_the_registry_not_the_role_name():
    """A primitive's tag is never derived, even when its role name is one a
    derived op also uses; every tag a derived feature makes is derived."""
    p = Everything().record()
    built = evaluate(p)
    tags = built.body.table.all_tags()
    primitives = {t for t in tags if t.feature in (p.base, p.peg)}
    derived = tags - primitives
    assert primitives and derived
    assert not any(_is_derived(t) for t in primitives)
    assert all(_is_derived(t) for t in derived)
    assert _is_derived(Tag(p.hole, "wall"))
    assert not _is_derived(Tag(p.base, "bottom"))


@pytest.mark.parametrize("role", sorted(set().union(*PRIMITIVE_ROLES.values())))
def test_no_primitive_role_is_derived_on_a_primitive(role):
    p = Everything().record()
    assert not _is_derived(Tag(p.base, role))
