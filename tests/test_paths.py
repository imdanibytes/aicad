"""`aicad.paths.resolve` (plan 1d Task 2): a dotted path from the root part
to a part, feature, face ref (plain or derived, in the bracket syntax of
`str(Tag)`) or port; `unknown-path` with close matches otherwise."""
import pytest

from aicad import Box, Holes, Length, Part, build, mate, mm
from aicad.core.features import Fillet, Shell
from aicad.core.graph import Feature, Ref
from aicad.core.part import Port
from aicad.errors import AicadError
from aicad.paths import resolve, valid_paths


class Lid(Part):
    thickness: Length = 2 * mm

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, self.thickness)
        self.round = Fillet(1 * mm, edges_between=(self.plate.top, self.plate.front))
        self.port("hinge", self.plate.bottom)


class Enclosure(Part):
    def build(self):
        self.base = Box(60 * mm, 40 * mm, 20 * mm)
        self.edge = Fillet(3 * mm, edges_between=(self.base.front, self.base.left))
        self.shell = Shell(self.base.top, 2 * mm)
        self.holes = Holes(3 * mm).through(self.base.bottom)
        self.port("top", self.shell.rim)
        self.lid = Lid()
        self.port("hinge", self.lid.hinge)
        mate(self.top, self.lid.hinge)


@pytest.fixture(scope="module")
def built():
    result = build(Enclosure())
    assert result.ok, str(result)
    return result.built


@pytest.fixture(scope="module")
def root(built):
    return built.part


def _same_ref(a: Ref, b: Ref) -> bool:
    return isinstance(a, Ref) and isinstance(b, Ref) and a.tag == b.tag


# --- every form --------------------------------------------------------------------------------------------


def test_the_root_and_a_part(root):
    assert resolve(root, "enclosure") is root
    assert resolve(root, "enclosure.lid") is root.lid


def test_a_feature(root):
    assert resolve(root, "enclosure.lid.plate") is root.lid.plate
    assert resolve(root, "enclosure.shell") is root.shell


def test_a_ref(root):
    ref = resolve(root, "enclosure.lid.plate.top")
    assert _same_ref(ref, root.lid.plate.top)
    assert _same_ref(resolve(root, "enclosure.shell.rim"), root.shell.rim)


def test_a_derived_ref_with_one_source(root):
    ref = resolve(root, "enclosure.shell.inner[enclosure.base.bottom]")
    assert _same_ref(ref, root.shell.inner(root.base.bottom))
    assert str(ref) == "enclosure.shell.inner[enclosure.base.bottom]"


def test_a_derived_ref_between_two_faces_in_either_order(root):
    expected = root.edge.between(root.base.front, root.base.left)
    for text in ("enclosure.edge.face[enclosure.base.front, enclosure.base.left]",
                 "enclosure.edge.face[enclosure.base.left,enclosure.base.front]"):
        assert _same_ref(resolve(root, text), expected)
    lid = root.lid
    assert _same_ref(resolve(root, "enclosure.lid.round.face[enclosure.lid.plate.front, enclosure.lid.plate.top]"),
                     lid.round.between(lid.plate.top, lid.plate.front))


def test_a_nested_derived_ref(root):
    inner_of_blend = root.shell.inner(root.edge.between(root.base.front, root.base.left))
    ref = resolve(root, str(inner_of_blend))
    assert str(inner_of_blend) == ("enclosure.shell.inner[enclosure.edge.face[enclosure.base.front, "
                                   "enclosure.base.left]]")
    assert _same_ref(ref, inner_of_blend)


def test_a_port_and_a_forwarded_port(root):
    assert resolve(root, "enclosure.lid.hinge") is root.lid.ports["hinge"]
    forwarded = resolve(root, "enclosure.hinge")
    assert isinstance(forwarded, Port) and forwarded is root.ports["hinge"] and forwarded.via is root.lid.hinge


def test_resolving_below_a_subpart_root(root):
    # paths are always full paths, from whichever part is given as the root
    assert resolve(root.lid, "enclosure.lid.plate") is root.lid.plate


# --- unknown paths ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("path, suggestion", [
    ("enclosure.lidd", "enclosure.lid"),
    ("enclosure.lid.plat", "enclosure.lid.plate"),
    ("enclosure.lid.plate.topp", "enclosure.lid.plate.top"),
    ("enclosure.lid.hinj", "enclosure.lid.hinge"),
    ("enclosur.lid", "enclosure.lid"),
    ("enclosure.shell.rimm", "enclosure.shell.rim"),
])
def test_an_unknown_path_suggests_close_matches(root, path, suggestion):
    with pytest.raises(AicadError) as info:
        resolve(root, path)
    err = info.value
    assert err.code == "unknown-path" and err.path == path
    assert suggestion in err.message
    assert str(err).startswith(f"{path}: ")


@pytest.mark.parametrize("path", [
    "",
    "enclosure.",
    ".enclosure",
    "enclosure..lid",
    "enclosure.shell.inner[enclosure.base.bottom",   # unbalanced
    "enclosure.shell.inner[enclosure.base.bottom]]",
    "enclosure.shell.inner[]",
    "enclosure.shell.inner[enclosure.base.bottom].x",  # nothing after a bracket
    "enclosure.shell.inner",                         # a derived role needs its source
    "enclosure.shell.inner[enclosure.base.bottom, enclosure.base.top]",  # one source, not two
    "enclosure.edge.face[enclosure.base.front]",      # two sources, not one
    "enclosure.base.top[enclosure.base.bottom]",      # not a derived role
    "enclosure.shell.inner[enclosure.lid]",           # a source must be a face
    "enclosure.shell.inner[enclosure.hinge]",         # a port is not a face ref here
    "enclosure.shell.inner[lid.plate.top]",           # sources are root-based too
    "enclosure.lid.plate.top.more",
    "enclosure.lid.hinge.more",
    "__import__('os').system('true')",
    "enclosure.__class__",
    "enclosure._features",
])
def test_malformed_or_invalid_paths_are_unknown_path(root, path):
    with pytest.raises(AicadError) as info:
        resolve(root, path)
    assert info.value.code == "unknown-path"


def test_a_non_string_path_is_unknown_path(root):
    with pytest.raises(AicadError) as info:
        resolve(root, 3)
    assert info.value.code == "unknown-path"


def test_valid_paths_lists_parts_features_refs_and_ports(root):
    paths = valid_paths(root)
    assert paths[0] == "enclosure"
    for p in ("enclosure.lid", "enclosure.base", "enclosure.base.top", "enclosure.shell.rim", "enclosure.hinge",
              "enclosure.lid.plate.front", "enclosure.lid.hinge", "enclosure.holes.wall"):
        assert p in paths
    assert len(paths) == len(set(paths))


# --- a partial tree -----------------------------------------------------------------------------------------


class Broken(Part):
    def build(self):
        self.plate = Box(10 * mm, 10 * mm, 2 * mm)
        raise ValueError("boom")


class Holder(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.bad = Broken()
        self.bad.plate  # records `bad`, which raises
        self.never = Box(1 * mm, 1 * mm, 1 * mm)


def test_resolving_in_a_partial_tree():
    part = Holder()
    result = build(part)
    assert not result.ok
    assert isinstance(resolve(part, "holder.base"), Box)
    assert _same_ref(resolve(part, "holder.bad.plate.top"), Ref(resolve(part, "holder.bad.plate"), "top"))
    with pytest.raises(AicadError) as info:
        resolve(part, "holder.never")
    assert info.value.code == "unknown-path"


# --- round trip ---------------------------------------------------------------------------------------------


def _everything(part: Part):
    """Every part, feature, plain ref (each role a feature has) and port under `part`."""
    yield part
    for feature in part.features:
        yield feature
        for role in feature.declared_roles():
            yield Ref(feature, role)
    yield from part.ports.values()
    for child in part.children.values():
        yield from _everything(child)


def _tags(built):
    """Every tag on the evaluated bodies, derived ones included."""
    yield from built.local_body.table.all_tags() if built.local_body is not None else ()
    for child in built.children.values():
        yield from _tags(child)


def test_every_node_ref_and_port_round_trips(root):
    seen = 0
    for x in _everything(root):
        got = resolve(root, str(x))
        if isinstance(x, Ref):
            assert _same_ref(got, x), str(x)
        else:
            assert got is x, str(x)
        seen += 1
    assert seen >= 28  # 2 parts, 6 features, 17 refs, 3 ports


def test_every_tag_on_the_evaluated_bodies_round_trips(built, root):
    tags = set(_tags(built))
    derived = [t for t in tags if t.source is not None]
    assert len(derived) >= 5  # shell inners and fillet faces
    for tag in tags:
        got = resolve(root, str(tag))
        assert isinstance(got, Ref) and got.tag == tag, str(tag)


def test_resolve_never_evaluates_the_path(root, monkeypatch):
    import builtins

    def forbidden(*args, **kwargs):
        raise AssertionError("eval used")

    monkeypatch.setattr(builtins, "eval", forbidden)
    assert resolve(root, "enclosure.shell.inner[enclosure.base.bottom]") is not None


def test_resolved_kinds(root):
    assert isinstance(resolve(root, "enclosure.lid"), Part)
    assert isinstance(resolve(root, "enclosure.base"), Feature)
    assert isinstance(resolve(root, "enclosure.base.top"), Ref)
    assert isinstance(resolve(root, "enclosure.top"), Port)


# --- one namespace per part: ports never clash with features, parts or params ------------------------------


def _duplicate(part: Part):
    with pytest.raises(AicadError) as info:
        part.record()
    assert info.value.code == "duplicate-name"
    return info.value


class PortAfterFeature(Part):
    def build(self):
        self.mount = Box(10 * mm, 10 * mm, 2 * mm)
        self.port("mount", self.mount.top)


class PortAfterChild(Part):
    def build(self):
        self.lid = Lid()
        self.port("lid", self.lid.hinge)


class PortNamedLikeAParam(Part):
    wall: Length = 2 * mm

    def build(self):
        self.base = Box(10 * mm, 10 * mm, self.wall)
        self.port("wall", self.base.top)


class FeatureAfterPort(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 2 * mm)
        self.port("mount", self.base.top)
        self.mount = Box(5 * mm, 5 * mm, 2 * mm)


class ChildAfterPort(Part):
    def build(self):
        self.base = Box(10 * mm, 10 * mm, 2 * mm)
        self.port("lid", self.base.top)
        self.lid = Lid()


def test_a_port_named_like_a_feature_is_a_duplicate_name():
    err = _duplicate(PortAfterFeature())
    assert err.path == "port_after_feature"
    assert err.message == ("'mount' is already a feature; ports and features share one namespace, "
                           "pick another port name")


def test_a_port_named_like_a_child_part_is_a_duplicate_name():
    err = _duplicate(PortAfterChild())
    assert err.message == ("'lid' is already a child part; ports and parts share one namespace, "
                           "pick another port name")


def test_a_port_named_like_a_param_is_a_duplicate_name():
    err = _duplicate(PortNamedLikeAParam())
    assert err.message == ("'wall' is already a parameter; ports and parameters share one namespace (self.wall, the "
                           "path port_named_like_a_param.wall and -o wall= all name the parameter), pick another port "
                           "name, like 'wall_port' (a motion's port is often named for the motion: 'folding' beside a "
                           "'fold' angle)")


def test_a_feature_named_like_a_port_is_a_duplicate_name():
    err = _duplicate(FeatureAfterPort())
    assert err.path == "feature_after_port"
    assert err.message == ("'mount' is already a port; features and ports share one namespace, "
                           "pick another feature name")


def test_a_child_named_like_a_port_is_a_duplicate_name():
    err = _duplicate(ChildAfterPort())
    assert err.message == ("'lid' is already a port; parts and ports share one namespace, "
                           "pick another part name")


def test_the_round_trip_case_that_used_to_collide_now_fails_at_record_time():
    # before: `port_after_feature.mount` named both the feature and the port,
    # and resolve() could only ever return the feature
    part = PortAfterFeature()
    result = build(part)
    assert not result.ok and result.diagnostics[0].code == "duplicate-name"
    assert isinstance(resolve(part, "port_after_feature.mount"), Box)  # the partial tree has no port


# --- paths._DERIVED matches the features' derived-ref methods ------------------------------------------------


def _feature_classes() -> list[type]:
    import aicad.core.features as features

    out, todo = [], [Feature]
    while todo:
        for sub in todo.pop().__subclasses__():
            todo.append(sub)
            if sub.__module__ == features.__name__ and not sub.__name__.startswith("_"):  # bases can't be built
                out.append(sub)
    return out


def _instances() -> dict[type, Feature]:
    face = Ref(Box(1 * mm, 1 * mm, 1 * mm), "top")
    from aicad import (Chamfer, Cylinder, Draft, Extrude, HelicalSweep, Loft, Revolve, Sketch, Spine, Split, Sweep,
                       Wrap, deg)
    from aicad.kits.mould import Rib
    from aicad.core.features import Placed

    return {
        Placed: Placed(),
        Box: Box(1 * mm, 1 * mm, 1 * mm),
        Cylinder: Cylinder(1 * mm, 1 * mm),
        Holes: Holes(1 * mm),
        Fillet: Fillet(1 * mm, edges_of=face),
        Chamfer: Chamfer(1 * mm, edges_of=face),
        Shell: Shell(face, 1 * mm),
        Extrude: Extrude(Sketch.rect(1 * mm, 1 * mm), 1 * mm),
        Rib: Rib(Sketch.stroke([(0 * mm, 0 * mm), (5 * mm, 0 * mm)], 1 * mm), 1 * mm),
        Revolve: Revolve(Sketch.rect(1 * mm, 1 * mm), offset=-0.5 * mm),
        Loft: Loft([Sketch.rect(1 * mm, 1 * mm), Sketch.rect(1 * mm, 1 * mm).at(0 * mm, 0 * mm, 1 * mm)]),
        Split: Split(face, at=face),
        Draft: Draft(face, 1 * deg, neutral=face),
        HelicalSweep: HelicalSweep(Sketch.rect(0.5 * mm, 0.5 * mm).at(2 * mm, 0 * mm), 1 * mm, 3 * mm),  # G2a
        Sweep: Sweep(Sketch.circle(1 * mm), Spine.lines([(0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 5 * mm)])),
        Wrap: Wrap(Sketch.rect(1 * mm, 1 * mm), onto=face, depth=0.1 * mm),  # freeform round two
    }


def test_derived_roles_match_every_derived_ref_method():
    import inspect

    from aicad.paths import _derived_roles

    instances = _instances()
    classes = _feature_classes()
    assert set(classes) <= set(instances), "add an instance of each new feature type to _instances()"
    found: dict[type, dict[str, int]] = {}
    for cls in classes:
        feature = instances[cls]
        callables = [(r, getattr(feature, r)) for r in type(feature).ROLES if callable(getattr(feature, r, None))]
        for name, method in inspect.getmembers(feature, inspect.ismethod) + callables:  # a Split's below(ref)
            if name.startswith("_"):
                continue
            required = [p for p in inspect.signature(method).parameters.values()
                        if p.default is inspect.Parameter.empty
                        and p.kind in (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)]
            dummies = [Ref(Box(1 * mm, 1 * mm, 1 * mm), "top") for _ in required]
            try:
                out = method(*dummies)
            except (AicadError, TypeError, AttributeError):
                continue
            if isinstance(out, Ref) and out.source is not None:
                arity = len(out.source) if isinstance(out.source, tuple) else 1
                found.setdefault(cls, {})[out.role] = arity
        assert _derived_roles(feature) == found.get(cls, {}), cls.__name__
    assert found  # the probe really finds Shell.inner and Fillet.between
