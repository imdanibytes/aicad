"""M2d Task 3: `allow(code, reason, on=x)` (spec §4.2, friction 28). A
scoped allow suppresses a diagnostic of `code` only when every flag the
diagnostic carries is `x` or inside `x` (a face ref's faces, a pattern's
instances); a body lint's flags are the features (or instances) behind
its flagged faces. Several scoped allows of one code coexist, each unused
one its own `unused-allow`; `on=` of something not of this part is
`bad-allow`. Without `on=`, the whole-part allow is unchanged (the
existing allow tests in tests/test_build.py run as they were)."""
from pathlib import Path

import pytest

from aicad import Assembly, Box, Datum, Part, Pose, build, mm
from aicad.core.graph import AicadError

HERE = str(Path(__file__).resolve())


def line_of(marker: str) -> int:
    for i, line in enumerate(Path(HERE).read_text().splitlines(), start=1):
        if marker in line and "line_of(" not in line:
            return i
    raise AssertionError(marker)


def of(diags, code):
    return [d for d in diags if d.code == code]


class Fins(Part):
    """Two 0.5mm fins on a plate, each a thin wall (fdm's min_wall is 0.8mm),
    far apart so each wall is one fin's."""

    process = "fdm"
    scope = "none"  # which allow build() makes: a plain class attribute, set by `fins()`

    def build(self):
        self.base = Box(60 * mm, 20 * mm, 5 * mm)
        self.deck = Datum.offset(self.base.top, 0 * mm)
        self.fin_a = Box(0.5 * mm, 20 * mm, 10 * mm).on(self.deck, offset=(-20 * mm, 0 * mm))
        self.fin_b = Box(0.5 * mm, 20 * mm, 10 * mm).on(self.deck, offset=(20 * mm, 0 * mm))
        if self.scope == "a":
            self.allow("thin-wall", reason="a vent louvre", on=self.fin_a)  # marker: allow fin_a
        elif self.scope == "b":
            self.allow("thin-wall", reason="a vent louvre", on=self.fin_b)
        elif self.scope == "both":
            self.allow("thin-wall", reason="a vent louvre", on=self.fin_a)
            self.allow("thin-wall", reason="a vent louvre", on=self.fin_b)
        elif self.scope == "face":
            self.allow("thin-wall", reason="a vent louvre", on=self.fin_a.side)
        elif self.scope == "unused":
            self.allow("thin-wall", reason="a vent louvre", on=self.fin_a)
            self.allow("thin-wall", reason="the base is thick", on=self.base)  # marker: unused scoped allow


def fins(scope: str, base: type = Fins) -> Part:
    """A `base` part (path `fins`) whose build() makes the allows of `scope`."""
    return type("Fins", (base,), {"scope": scope})()


def _walls(result):
    """`{fin: suppressed_reason}` of the thin-wall diagnostics, by the fin
    the wall belongs to (read from its x location: fin_a at -20mm)."""
    out = {}
    for d in of(result.diagnostics, "thin-wall"):
        fin = "fin_a" if d.location[0] < 0 else "fin_b"
        assert fin not in out
        out[fin] = d.suppressed_reason
    return out


def test_without_an_allow_both_fins_warn():
    assert _walls(build(fins("none"))) == {"fin_a": None, "fin_b": None}


@pytest.mark.parametrize("scope, expected", [
    ("a", {"fin_a": "a vent louvre", "fin_b": None}),
    ("b", {"fin_a": None, "fin_b": "a vent louvre"}),
    ("both", {"fin_a": "a vent louvre", "fin_b": "a vent louvre"}),
    ("face", {"fin_a": "a vent louvre", "fin_b": None}),
])
def test_a_scoped_allow_suppresses_only_its_own_features_diagnostics(scope, expected):
    result = build(fins(scope))
    assert _walls(result) == expected
    assert of(result.diagnostics, "unused-allow") == []


def test_two_scoped_allows_of_one_code_one_unused():
    result = build(fins("unused"))
    assert _walls(result) == {"fin_a": "a vent louvre", "fin_b": None}
    [d] = of(result.diagnostics, "unused-allow")
    assert (d.level, d.path) == ("info", "fins")
    assert d.source == f"{HERE}:{line_of('# marker: unused scoped allow')}"
    assert d.message.startswith("fins: allow('thin-wall', on=fins.base) suppressed nothing")


class Comb(Part):
    """A pattern of three thin fins; the allow covers instance 1 only."""

    process = "fdm"

    def build(self):
        self.base = Box(60 * mm, 20 * mm, 5 * mm)
        self.fins = Box(0.5 * mm, 20 * mm, 10 * mm).on(self.base.top).at_each(
            [Pose(-20 * mm, 0 * mm), Pose(0 * mm, 0 * mm), Pose(20 * mm, 0 * mm)])
        self.allow("thin-wall", reason="the middle fin is a breakaway tab", on=self.fins[1])


def test_a_scoped_allow_on_a_pattern_instance():
    walls = sorted(of(build(Comb()).diagnostics, "thin-wall"), key=lambda d: d.location[0])
    assert [d.suppressed_reason for d in walls] == [None, "the middle fin is a breakaway tab", None]


def test_an_allow_on_a_whole_pattern_covers_its_instances():
    class Comb2(Comb):
        def build(self):
            self.base = Box(60 * mm, 20 * mm, 5 * mm)
            self.fins = Box(0.5 * mm, 20 * mm, 10 * mm).on(self.base.top).at_each(
                [Pose(-20 * mm, 0 * mm), Pose(20 * mm, 0 * mm)])
            self.allow("thin-wall", reason="vents", on=self.fins)

    walls = of(build(Comb2()).diagnostics, "thin-wall")
    assert len(walls) == 2 and all(d.suppressed_reason == "vents" for d in walls)


class Plate(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.port("top", self.base.top)


def _error(part) -> AicadError:
    with pytest.raises(AicadError) as info:
        part.record()
    return info.value


def test_an_allow_on_a_childs_port_is_bad_allow():
    class Rack(Assembly):
        def build(self):
            self.plate = Plate()
            self.allow("unused-port", reason="spare", on=self.plate.top)

    err = _error(Rack())
    assert err.code == "bad-allow"
    assert str(err).startswith("rack: ")
    assert "rack.plate.top" in err.message and "not of rack" in err.message


def test_an_allow_on_another_parts_feature_is_bad_allow():
    other = Plate()
    other.record()

    class Lone(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.allow("thin-wall", reason="borrowed", on=other.base)

    err = _error(Lone())
    assert err.code == "bad-allow" and "plate.base" in err.message


def test_an_allow_on_something_that_is_not_a_feature_or_port_is_bad_allow():
    class Lone(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.allow("thin-wall", reason="what", on="base")

    err = _error(Lone())
    assert err.code == "bad-allow" and "on=" in err.message


def test_an_unscoped_allow_still_covers_the_whole_part():
    class Loose(Fins):
        def build(self):
            super().build()
            self.allow("thin-wall", reason="all vents")

    assert _walls(build(fins("none", Loose))) == {"fin_a": "all vents", "fin_b": "all vents"}


def test_a_scoped_and_an_unscoped_allow_of_one_code_coexist():
    class Both(Fins):
        def build(self):
            super().build()
            self.allow("thin-wall", reason="all vents")

    result = build(fins("a", Both))
    # the scoped allow names fin_a's wall; the whole-part allow takes the rest
    assert _walls(result) == {"fin_a": "a vent louvre", "fin_b": "all vents"}
    assert of(result.diagnostics, "unused-allow") == []
