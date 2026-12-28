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


# --- fix round 1 (M2d Task 3 review) ---------------------------------------------------------------


class SparePlate(Part):
    """A plate with a spare port, allowed on that port."""

    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.spare = self.port("spare", self.base.top)
        self.allow("unused-port", reason="for a later accessory", on=self.spare)


def test_unused_port_flags_its_port_so_an_allow_on_it_covers_it():
    class Rack(Assembly):
        def build(self):
            self.plate = SparePlate()

    result = build(Rack())
    [d] = of(result.diagnostics, "unused-port")
    assert d.path == "rack.plate.spare"
    assert d.flags == frozenset({result.built.part.plate.ports["spare"]})
    assert d.suppressed_reason == "for a later accessory"
    assert of(result.diagnostics, "unused-allow") == []


@pytest.mark.parametrize("code", ["exceeds-build-volume", "fragile-reference", "uncacheable-part", "draft-reduces"])
def test_on_is_refused_for_a_code_that_flags_nothing(code):
    from aicad.diagnostics import scopable

    assert code not in scopable()

    class Lone(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 5 * mm)
            self.allow(code, reason="why not", on=self.base)

    err = _error(Lone())
    assert err.code == "bad-allow"
    assert f"allow('{code}', on=...)" in err.message
    assert "whole part" in err.message
    assert "thin-wall" in err.message  # the codes that take on=


def test_the_scopable_codes_are_the_lints_that_flag():
    from aicad.diagnostics import allowable, scopable
    from aicad.kit import every_kit

    every_kit()  # each kit's are its own to say

    assert set(scopable()) <= set(allowable())
    assert set(scopable()) == {"thin-wall", "potential-overhang", "unused-port", "port-obstructed", "load-on-brace",
                             "load-across-layers", "opening-too-small", "load-unsupported",
                             "load-unstated", "internal-void",
                             # R2 Task 10: the CNC lints flag their feature's faces
                             "cnc-hole-depth", "cnc-hole-entry", "cnc-small-hole", "cnc-tap-depth", "cnc-thread",
                             # R2 Task 11: the B-rep ones too, but setups, stock and rail datums (the whole part)
                             "cnc-inside-corner", "cnc-pocket-depth", "cnc-thin-wall", "cnc-tall-wall", "cnc-undercut",
                             "cnc-acute-edge",
                             # the vise example: the casting lints flag the faces they read
                             "cast-draft", "cast-undercut", "cast-thin-wall", "cast-inside-corner", "cast-hole-tilt", "cast-closed-pocket",
                             # the forging and wire EDM lints flag the faces they read
                             "forge-draft", "forge-undercut", "forge-thin-wall", "forge-rib", "forge-inside-corner",
                             "forge-outside-corner", "wire-path", "wire-corner", "wire-narrow",
                             # the tire example: the moulding lints flag the faces they read
                             "mould-draft", "mould-undercut", "mould-thin-wall", "mould-inside-corner", "mould-closed-pocket",
                             # mould tooling: core pins, sink and ribs flag the faces they read
                             "mould-core-pin", "mould-sink", "mould-rib",
                             "turn-off-axis", "wound-cut",
                             # plan rev 2 item 10: a gear's shoulder and its hub's keyway
                             "gear-runout", "gear-keyway",
                             # hardware spec §5: the boss-sink note flags its pilots, sheet-clinch its Holes
                             "mould-boss-sink", "sheet-clinch",
                             # the PC case: the sheet lints flag the flange, hole or louvre they read (not the whole
                             # part's unfold and blank)
                             "sheet-size", "sheet-bend-radius", "sheet-flange-length", "sheet-hole-bend",
                             "sheet-hole-edge", "sheet-bend-relief", "sheet-louvre",
                             # sheet metal round two: the corner, hem, form or bend they read
                             "sheet-corner", "sheet-hem", "sheet-form", "sheet-bend-order", "sheet-brake-force",
                             # plan rev 2 item 10: the cutting lints flag the face or hole they read (not the plate's
                             # thickness and stock)
                             "cut-profile", "cut-small-hole",
                             # the resin lints flag the hole, hollow or plate edge they read or narrow pocket (not a layer or the size)
                             "sla-supports-inside", "sla-suction-cup", "sla-first-layers", "sla-hard-to-wash",
                             # R2 fix F (T10 I1): screw_fits' short-engagement flags its into= holes
                             "short-engagement",
                             # W3 fix batch 7: cables_ok's cable-current flags its cable
                             "cable-current",
                             # W3 fix batch 15: electrics_ok's driver-current flags the driver's port
                             "driver-current",
                             # hole-edge flags its Holes feature; parts-overlap its two parts
                             "hole-edge", "parts-overlap", "thread-engagement", "rests-on-edge",
                             # findings and allows round two: cut-second-wall flags its hole's instance
                             "cut-second-wall",
                             # the mech kit's Kit(scopable=): the belt checks flag their belt
                             "belt-mesh", "belt-idler", "belt-face", "belt-tensioner", "belt-align"}


def test_an_allow_on_a_ports_own_face_covers_port_obstructed():
    class Hanger(Part):
        process = "sls"

        def build(self):
            self.shelf = Box(40 * mm, 100 * mm, 5 * mm)
            self.knob = Box(12 * mm, 12 * mm, 5 * mm).on(self.shelf.top, offset=(0 * mm, 44 * mm))
            self.port("seat", self.shelf.top)
            self.allow("port-obstructed", reason="a hook rail, not a shelf", on=self.shelf.top)

    result = build(Hanger())
    [d] = of(result.diagnostics, "port-obstructed")
    assert d.suppressed_reason == "a hook rail, not a shelf"
    assert of(result.diagnostics, "unused-allow") == []


def test_identical_scoped_allows_are_one():
    class Twice(Fins):
        def build(self):
            super().build()
            self.allow("thin-wall", reason="a vent louvre", on=self.fin_a.side)
            self.allow("thin-wall", reason="a vent louvre", on=self.fin_a.side)
            self.allow("thin-wall", reason="the base", on=self.base.top)
            self.allow("thin-wall", reason="the base", on=self.base.top)

    part = fins("none", Twice)
    part.record()
    assert len(part.scoped_allows) == 2
    result = build(part)
    assert _walls(result) == {"fin_a": "a vent louvre", "fin_b": None}
    [d] = of(result.diagnostics, "unused-allow")  # the base's, once
    assert "on=fins.base.top" in d.message


# --- an allow on a part deeper down (the enclosure review, 2026-11-16) -------------------------------------------
# `allow(code, on=self.shell.body)` from an assembly whose child is a kit's sub-assembly crashed (its owner read None):
# a part below the allowing one, at any depth, is a target as a direct child is.


class Holder(Assembly):
    """A sub-assembly holding a `Fins` part (a kit's sub-assembly: its build() is not the caller's to edit)."""

    def build(self):
        self.fins = fins("none")


def test_an_allow_on_a_grandchild_part_covers_its_diagnostics():
    class Rack(Assembly):
        def build(self):
            self.holder = Holder()
            self.allow("thin-wall", reason="vents, both", on=self.holder.fins)

    result = build(Rack())
    walls = of(result.diagnostics, "thin-wall")
    assert len(walls) == 2 and all(d.suppressed_reason == "vents, both" for d in walls)
    assert of(result.diagnostics, "unused-allow") == []


def test_an_allow_on_a_part_of_another_tree_is_bad_allow_not_a_crash():
    other = Holder()
    other.record()

    class Rack(Assembly):
        def build(self):
            self.plate = Plate()
            self.allow("thin-wall", reason="borrowed", on=other.fins)

    err = _error(Rack())
    assert err.code == "bad-allow" and "is not of rack" in err.message and "holder" in err.message


class Blank(Part):
    """A 3000 x 100mm plate of 1.5mm sheet: its flat pattern over the 1250 x 2500mm stock sheet (`sheet-size`, a
    diagnostic that flags nothing narrower than its part)."""

    process = "sheet"
    material = "steel"

    def build(self):
        self.plate = Box(3000 * mm, 100 * mm, 1.5 * mm)


class Blanks(Assembly):
    """A kit's sub-assembly of two blanks."""

    def build(self):
        self.big = Blank()
        self.other = Blank().at(0 * mm, 200 * mm, 0 * mm)


def test_a_scoped_allow_on_a_grandchild_covers_its_flagless_diagnostic_only():
    class Shop(Assembly):
        def build(self):
            self.kit = Blanks()
            self.allow("sheet-size", reason="welded from two blanks", on=self.kit.big)

    result = build(Shop())
    sizes = {d.path: d.suppressed_reason for d in of(result.diagnostics, "sheet-size")}
    assert sizes == {"shop.kit.big": "welded from two blanks", "shop.kit.other": None}, sizes
    assert of(result.diagnostics, "unused-allow") == []
