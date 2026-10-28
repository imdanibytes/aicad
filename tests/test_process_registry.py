"""The process registry (`aicad.process.PROCESSES`): each process is wired through its one entry. Its settings section
is read by `aicad.profile`, its body lints come from its `lints_module`, its machined and printed flags decide
`machined()`, `is_printed()` and the fab pack's part file (`part_file_of`), its `fab_module` writes the pack's own
folder, its `tolerance` the drawing's general tolerance, and its `colour` the assembly STEP's. These tests hold every
place that reads the registry to it, and pin what each process was before the registry (no behaviour change)."""
import importlib

from hypothesis import given
from hypothesis import strategies as st

from aicad import Part
from aicad.lints import LINTS
from aicad.process import PROCESSES, is_printed, machined, part_file_of
from aicad.profile import _PROCESS_CHECKS, _PROCESS_READERS, _SECTIONS, Profile

KINDS = tuple(PROCESSES)


def test_the_registry_pins_each_process_as_it_was_wired():
    flags = {k: (p.machined, p.printed, p.part_file, p.tolerance, p.fab_module) for k, p in PROCESSES.items()}
    assert [k for k, p in PROCESSES.items() if p.own_axes] == ["mould"]  # its STEP and blank in its own axes
    assert flags == {
        "fdm": (False, True, "stl", False, None),
        "sls": (False, True, "stl", False, None),
        "cnc": (True, False, None, True, None),
        "cast": (True, False, None, False, "aicad.kernel.fab_cast"),
        "mould": (False, False, "step", False, None),
        "turn": (True, False, None, True, None),
        "tube": (True, False, None, False, "aicad.kernel.fab_welds"),
        "sheet": (False, False, "step", False, "aicad.kernel.fab_sheet"),
        "timber": (True, False, None, False, "aicad.kernel.fab_timber"),
        "wood": (False, False, "step", False, "aicad.kernel.fab_wood"),
        "wound": (False, False, "step", False, None),
        "none": (None, False, None, False, None),
    }


def test_each_lints_module_implements_its_process_lints():
    from aicad.kernel.lint import BODY_LINTS

    core = {"thin-wall", "potential-overhang", "exceeds-build-volume", "hole-edge"}  # kernel.lint's own
    for kind, p in PROCESSES.items():
        own = set(p.lints) - core
        if p.lints_module is None:
            assert not own, kind
            continue
        module = importlib.import_module(p.lints_module)
        assert set(module.CODES) <= own, kind  # a turned part runs the cnc drilled-hole lints too
        for code in module.CODES:
            assert callable(module.lint(code)) and BODY_LINTS[code] is not None
        assert all(LINTS[code].processes is None or kind in LINTS[code].processes for code in p.lints), kind


def test_each_settings_section_has_a_reader_and_is_a_section():
    for kind, p in PROCESSES.items():
        if p.settings is None:
            continue
        assert p.settings in _SECTIONS, kind
        assert p.settings == "fdm" or p.settings in _PROCESS_READERS, kind
    assert set(_PROCESS_CHECKS) <= set(_PROCESS_READERS)


def test_each_fab_module_has_the_pack_interface():
    for kind, p in PROCESSES.items():
        if p.fab_module is None:
            continue
        module = importlib.import_module(p.fab_module)
        assert isinstance(module.INDEX, str) and module.INDEX.endswith(".md"), kind
        assert module.README and all(len(row) == 2 for row in module.README), kind
        assert callable(module.pack), kind


def test_colours_come_from_the_registry():
    from aicad.kernel.xcaf import COLOURS

    assert {k: COLOURS[k] for k in PROCESSES} == {k: p.colour for k, p in PROCESSES.items()}
    assert COLOURS["cnc"] == COLOURS["self"] == "#4A78A8" and COLOURS["fdm"] == COLOURS["sls"] == "#E8892B"
    assert COLOURS["none"] == "#9A9A9A"


def test_is_printed_reads_the_registry_and_refuses_nothing():
    assert [k for k in KINDS if is_printed(k)] == ["fdm", "sls"]
    assert not is_printed("laser") and not is_printed(None) and not is_printed(3)


def _part(kind: str, shop: str | None):
    attrs = {"process": kind, "build": lambda self: None}
    if shop is not None:
        attrs["shop"] = shop
    return type("P", (Part,), attrs)()


@given(st.sampled_from(KINDS), st.sampled_from((None, "self", "send-out")))
def test_machined_and_the_part_file_follow_the_registry(kind, shop):
    part, profile = _part(kind, shop), Profile()
    entry = PROCESSES[kind]
    expected = entry.machined if entry.machined is not None else shop == "self"
    assert machined(part, profile) is expected
    assert part_file_of(part, profile) == ("step" if expected else entry.part_file)
