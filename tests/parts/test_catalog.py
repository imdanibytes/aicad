"""The catalog finds the bought-in parts (D1 Task 1, spec §1, §9 criterion 3), says how to place each and where its
numbers come from, and prints a "your own:" line for every kind."""
import json
from dataclasses import dataclass
from typing import ClassVar
from unittest import mock

import pytest

from aicad.actions import catalog_item
from aicad.library.catalogue_search import lookup
from aicad.cli import main
from aicad.core.units import Quantity
from aicad.parts import PartError
from aicad.kits.cnc import tool_data
from aicad.parts.data import _BoughtIn, check_reply_keys
from aicad.materials import density
from aicad.profile import Profile


@pytest.mark.parametrize("query, name", [("lm8uu", "LM8UU"), ("LM8UU", "LM8UU"), ("t8", "T8"), ("tr8", "Tr8x2"),
                                         ("lead screw", "Tr8x2"), ("rod", "ROD8"), ("coupler", "COUPLER_5X8"),
                                         ("608", "608"), ("mgn12", "MGN12C"), ("flange", "T8"), ("nema 17", "NEMA17"),
                                         ("sk8", "SK8"), ("sc8uu", "SC8UU"), ("kfl08", "KFL08"), ("hex key", "KEY2.5")])
def test_the_probes_queries_find_the_part(query, name):
    assert name in [item.name for item in lookup(query)], [item.name for item in lookup(query)]


def test_aicad_catalog_lm8uu_says_how_to_place_it(capsys):
    """Spec §9.3: `aicad catalog lm8uu` finds the part."""
    assert main(["catalog", "lm8uu"]) == 0
    out = capsys.readouterr().out
    line = next(line for line in out.splitlines() if line.startswith("linear_bearing LM8UU"))
    assert "(from aicad.kits.mech import LM8UU)" in line and 'place it: LinearBearing("LM8UU")' in line
    assert "od=15mm" in line and "groove_pitch=17.5mm" in line and "source MYT" in line
    assert 'your own: LinearBearingSpec(name="LMK8UU"' in out


def test_a_typical_part_says_so(capsys):
    assert main(["catalog", "t8"]) == 0
    line = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("flange_nut T8"))
    assert "typical values: check your part" in line


def test_the_bearings_your_own_line_is_the_working_form_with_its_shoulders(capsys):
    """Probe FINDINGS quick fix 9 (found but didn't answer #1): the line read `Bearing(name="6000", ...)  (a
    BallBearingSpec(...) of aicad.parts adds its shoulders)`, which did not lead to the working form. It is that form,
    and it runs: hole.bore(shoulder=True) takes it."""
    from aicad import hole, mm  # noqa: F401 - the line's names
    from aicad.kits.mech import BallBearingSpec

    assert main(["catalog", "608"]) == 0
    line = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("your own: "))
    assert line.startswith('your own: BallBearingSpec(name="6000", bore=10*mm, od=26*mm, width=8*mm, '
                           'shaft_shoulder=12*mm, housing_shoulder=24*mm'), line
    code = line.removeprefix("your own: ").split("  (")[0]
    # eval is safe here: the text is aicad's own catalogue line, run with only these two names in scope
    spec = eval(code, {"__builtins__": {}, "BallBearingSpec": BallBearingSpec, "mm": mm})
    assert isinstance(spec, BallBearingSpec) and hole.bore(spec, fit="press", shoulder=True) is not None


@pytest.mark.parametrize("query, kind", [("608", "bearing"), ("rod", "rod"), ("nema 17", "motor"),
                                         ("coupler", "coupler"), ("mgn12", "rail"), ("kfl08", "pillow_block")])
def test_every_kind_has_a_your_own_line(capsys, query, kind):
    assert main(["catalog", query]) == 0
    assert any(line.startswith("your own: ") for line in capsys.readouterr().out.splitlines()), kind


def test_brass_and_fr4_are_built_in():
    assert density("brass") == 8.5 and density("fr4") == 1.85 and density("steel") == 7.85


@pytest.mark.parametrize("query, names", [
    ("bearing", {"LM8UU", "608", "F608", "SC8UU", "KFL08", "KP08"}),
    ("lead", {"Tr8x2", "Tr8x8(P2)"}),
    ("lead screw", {"Tr8x2", "Tr8x8(P2)"}),
    ("lm8uu bearing", {"LM8UU"}),
    ("608 bearing", {"608", "F608"}),
    ("mgn12 rail", {"MGN12"}),
    ("nema 17 motor", {"NEMA17"}),
    ("hex key 2.5", {"KEY2.5"}),
    ("scs8uu", {"SC8UU"}),
    ("linear", {"LM8UU", "MGN12"}),
    ("t8 lead screw", {"T8"}),
])
def test_a_kind_word_with_a_size_finds_the_bought_in_part(query, names):
    found = {item.name for item in lookup(query)}
    assert names <= found, (query, sorted(found))


def test_whole_words_only_for_the_kind_so_screw_is_not_a_screwdriver():
    assert not {i.name for i in lookup("screw")} & {"PH1", "PH2"}
    assert {"PH1", "PH2"} <= {i.name for i in lookup("screwdriver")}


def test_a_catalog_line_says_the_screws_it_takes_and_typical_once(capsys):
    assert main(["catalog", "tr8"]) == 0
    out = capsys.readouterr().out
    line = next(line for line in out.splitlines() if line.startswith("lead_screw Tr8x8(P2)"))
    assert "starts=4" in line and "lead=8mm" in line and line.count("check your part") == 1, line
    assert main(["catalog", "nema 17"]) == 0
    assert "screw=M3" in next(line for line in capsys.readouterr().out.splitlines() if line.startswith("motor NEMA17"))
    assert main(["catalog", "coupler"]) == 0
    lines = {line.split()[1]: line for line in capsys.readouterr().out.splitlines() if line.startswith("coupler ")}
    assert "set_screw=M3" in lines["COUPLER_5X8"] and "set_screw=M4" in lines["COUPLER_6_35X8"]


# --- attribute paths (probe FINDINGS quick fix 14: `NEMA17.holding` was an AttributeError; `torque.holding` was
# found by dir()) ------------------------------------------------------------------------------------------------

# the catalog's descriptive notes: derived text, not an attribute of the spec
NOTES = {"load", "holes_along", "needs", "weight", "section", "per"}


def _resolves(spec, path: str) -> bool:
    """Whether `spec.<path>` reads, a trailing `()` a method call."""
    obj = spec
    for part in path.removesuffix("()").split("."):
        if not hasattr(obj, part):
            return False
        obj = getattr(obj, part)
    return True


def test_the_nema_line_prints_the_path_of_the_holding_torque_with_its_band(capsys):
    assert main(["catalog", "nema 17"]) == 0
    line = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("motor NEMA17 "))
    assert "torque.holding=0.48N·m (tolerance 0.35 to 0.5N·m)" in line, line
    assert " holding=" not in line
    [spec] = [i for i in lookup("nema 17") if i.name == "NEMA17"]
    assert str(spec.torque.holding) == "0.48N·m"  # the path it prints reads


def test_the_nema_23s_supplies_are_a_method_path():
    from aicad.kits.mech.catalogue.data import NEMA23_M_2222

    extra = NEMA23_M_2222.extra()
    assert extra["torque.supplies()"] == "24/45/75V" and "supplies" not in extra


def test_every_key_a_bought_in_line_prints_reads_on_the_spec():
    """The line is `key=value` for each key of the spec's `extra()`: a user types the key (`spec.torque.holding`),
    so it is the attribute path (nested as `torque.holding`, a method as `torque.supplies()`), but for the notes."""
    from aicad.library.catalogue_search import all_items

    unreadable = {(type(item).__name__, key) for item in all_items() if getattr(item, "bought_in", False)
                  for key in item.extra() if key not in NOTES and not _resolves(item, key)}
    assert unreadable == set()


# --- the reply's own keys (R1 batch 2: Task 5 hit `ExtrusionSpec.module`) -------------------------------------------


@pytest.mark.parametrize("field_name", ["module", "part", "values"])
def test_a_spec_field_named_like_a_reply_key_is_refused_where_it_is_defined(field_name):
    """The catalog reply keeps `module` (the import's module), `part` (how to place it) and `values` ("typical" or
    "datasheet"): a spec field of that name overwrote them, so the line lost its "place it:" and its source. It is
    refused when the class is defined, naming the field to rename."""
    with pytest.raises(PartError) as exc:
        type("BadSpec", (_BoughtIn,), {"__annotations__": {"name": str, field_name: Quantity},
                                       "__module__": __name__, "kind": "bad"})
    assert f"field `{field_name}`" in exc.value.message and "rename it" in exc.value.message, exc.value.message


def test_a_spec_class_with_ordinary_fields_is_not_refused():
    @dataclass(frozen=True, repr=False)
    class GoodSpec(_BoughtIn):
        kind: ClassVar[str] = "good"
        name: str
        grid: Quantity
        source: str = ""

    assert GoodSpec("G", Quantity(5, "length")).values() == {"grid": Quantity(5, "length")}


def test_an_extra_named_like_a_reply_key_is_refused_in_the_reply():
    """`extra()` is free text in the reply's own namespace: an extra named `part` would hide how to place the part."""
    with mock.patch.object(type(tool_data.KRESS_800), "extra", lambda self: {"part": "x"}):
        with pytest.raises(PartError) as exc:
            catalog_item(tool_data.KRESS_800, Profile())
    assert "extra `part`" in exc.value.message and "rename it" in exc.value.message, exc.value.message


def test_a_dimension_named_like_a_non_bought_reply_key_prints_as_a_dimension(capsys):
    """The carriage's `clearance` (its underside over the rail's base) is a dimension: the catalog line printed it as
    "clearance value=3 unit=mm", read as the bolt hole clearances the non-bought items carry."""
    assert main(["catalog", "mgn12c"]) == 0
    line = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("carriage MGN12C"))
    assert "clearance=3mm" in line and "unit=mm" not in line, line
    assert main(["catalog", "mgn12c", "--json"]) == 0
    item = json.loads(capsys.readouterr().out)["items"][0]
    assert item["clearance"] == {"value": 3.0, "unit": "mm"}  # the reply is as before
    assert item["module"] == "aicad.kits.mech"  # the row is the mech kit's (open core O5)


def test_a_dimension_named_like_a_reply_key_is_refused_in_the_reply():
    """`check_reply_keys`' field branch: a dimension (a Quantity field) named `source` would overwrite the line's
    source in the flat reply."""
    @dataclass(frozen=True, repr=False)
    class OddSpec(_BoughtIn):
        kind: ClassVar[str] = "odd"
        name: str
        source: Quantity  # a dimension named like the reply's own `source`

    with pytest.raises(PartError) as exc:
        check_reply_keys(OddSpec("ODD", Quantity(3, "length")))
    assert "OddSpec ODD has the field `source`" in exc.value.message and "rename it" in exc.value.message, \
        exc.value.message
