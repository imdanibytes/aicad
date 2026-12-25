"""What a class declares, read one way everywhere: params from every base (#97), traits (#90), which features an
assembly takes (#91), the roles a feature has (#103), and a face between two others (#81)."""
import pytest

from aicad import Assembly, Box, Holes, Length, Part, Revolve, Sketch, Thread, Wrap, WrenchFlats, deg, hole, mm, traits
from aicad.kits.grown import Grow
from aicad.catalog import M3
from aicad.core.boolean import Cut, Meeting
from aicad.core.datums import Datum
from aicad.core.graph import Feature, ModelError
from aicad.errors import AicadError
from aicad.paths import resolve
from aicad.refs.tags import Tag, between
from tests.core.future_parts import OneNameMissing


class Root(Part):
    a: Length = 1 * mm


class Left(Root):
    pass


class Right(Root):
    a = 2 * mm
    b: Length = 20 * mm


class Child(Left, Right):
    pass


def test_params_come_from_every_base_with_the_default_python_finds():
    assert list(Child._param_specs) == ["a", "b"]
    assert Child._param_specs["a"][2] == Child.a == 2 * mm
    assert Child(b=5 * mm).b == 5 * mm


def test_one_annotation_that_does_not_evaluate_costs_no_other():
    assert set(OneNameMissing._param_specs) == {"width", "bolt"}


@pytest.mark.parametrize("kind", [set, list, tuple, frozenset])
def test_traits_of_any_collection_are_one_set(kind):
    class Lead(Part):
        traits = kind(["cable"])

    class Plain:
        traits = kind(["cable"])

    assert Lead.traits == frozenset({"cable"})
    assert traits.capabilities_of(Lead()) == traits.capabilities_of(Plain()) == frozenset(
        traits.TRAITS["cable"].capabilities)


def test_a_trait_named_bare_is_refused():
    with pytest.raises(ModelError, match="set of trait names"):
        type("Lead", (Part,), {"traits": "cable"})


def test_an_assembly_takes_only_datums_and_the_features_between_parts():
    from aicad.kits.sheet.features import Flange

    class Kit(Feature):
        pass

    assert all(cls._makes_body for cls in (Kit, Flange, Wrap, Grow, WrenchFlats, Thread, Holes, Box))
    assert not any(cls._makes_body for cls in (Datum, Cut, Meeting))

    class Bad(Assembly):
        def build(self):
            self.k = Kit()

    with pytest.raises(ModelError) as err:
        Bad().record()
    assert err.value.code == "assembly-feature"


class Plate(Part):
    def build(self):
        self.b = Box(20 * mm, 20 * mm, 5 * mm)
        self.plain = Holes(hole.clearance(M3), at=[(0 * mm, 0 * mm)]).through(self.b.top)
        self.seated = Holes(hole.clearance(M3, seat="counterbore"), at=[(6 * mm, 6 * mm)]).through(self.b.top)


@pytest.mark.parametrize("role", ["seat", "pocket", "slot", "clamp", "teeth"])
def test_a_path_names_no_role_a_plain_hole_lacks(role):
    part = Plate().record()
    with pytest.raises(AicadError, match=f"has no face '{role}'"):
        resolve(part, f"{part.path}.plain.{role}")


def test_a_path_names_the_roles_a_hole_has():
    part = Plate().record()
    for ref in (part.plain.wall, part.seated.seat):
        assert str(resolve(part, str(ref))) == str(ref)


def test_a_features_listings_leave_out_what_it_lacks():
    full = Revolve(Sketch.rect(4 * mm, 4 * mm).at(10 * mm, 0 * mm))
    part = Revolve(Sketch.rect(4 * mm, 4 * mm).at(10 * mm, 0 * mm), 90 * deg)
    assert full.declared_roles() == ["side"] and set(full.absent()) == {"start", "end"}
    assert part.declared_roles() == ["start", "end", "side"] and not part.absent()


def test_a_pair_matches_whichever_way_its_names_sort():
    class Aliased:
        ALIASES = {"z_top": ("end", None)}
        path = "p"

        def __str__(self):
            return self.path

    a = Aliased()
    query = Tag("f", "faces", source=between(Tag(a, "end"), Tag("p", "middle")))
    concrete = Tag("f", "faces", source=between(Tag(a, "end", key=0), Tag("p", "middle")))
    other = Tag("f", "faces", source=between(Tag(a, "end", key=0), Tag("p", "edge")))
    assert query.matches(concrete) and not query.matches(other)
