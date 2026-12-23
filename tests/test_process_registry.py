"""The process registry (`aicad.process.processes()`): each process is wired through its one entry. Its settings section
is read by `aicad.profile`, its body lints come from its `lints_module`, its machined and printed flags decide
`machined()`, `is_printed()` and the fab pack's part file (`part_file_of`), its `pack` writes the pack's own
folder, its `tolerance` the drawing's general tolerance, its `colour` the assembly STEP's, its `lints` and `scopable`
the allowable codes, its `blank` the BOM's blank words and its `part_check` its class settings. These tests hold every
place that reads the registry to it, and pin what each process was before the registry (no behaviour change)."""
import importlib

from hypothesis import given
from hypothesis import strategies as st

from aicad import Part
from aicad.lints import lints, processes_of
from aicad.kit import every_kit
from aicad.process import is_printed, machined, part_file_of, processes
from aicad.profile import Profile
from aicad.settings import section_names, sections

every_kit()  # every process is read
KINDS = tuple(processes())


def test_the_registry_pins_each_process_as_it_was_wired():
    flags = {k: (p.machined, p.printed, p.part_file, p.tolerance, p.pack) for k, p in processes().items()}
    assert [k for k, p in processes().items() if p.own_axes] == ["mould"]  # its STEP and blank in its own axes
    assert flags == {
        "fdm": (False, True, "stl", False, None),
        "sls": (False, True, "stl", False, None),
        "cnc": (True, False, None, True, None),
        "cast": (True, False, None, False, "aicad.kits.cast.kernel.fab_cast"),
        "forge": (True, False, None, False, "aicad.kits.forge.kernel.fab_forge"),
        "mould": (False, False, "step", False, "aicad.kits.mould.kernel.fab_mould"),
        "turn": (True, False, None, True, None),
        "gear": (True, False, None, True, None),  # plan rev 2 item 10: a turned blank, its teeth hobbed or shaped
        "tube": (True, False, None, False, "aicad.kits.weld.kernel.fab_welds"),
        "sla": (False, True, "stl", False, "aicad.kits.resin.kernel.fab_resin"),
        "sheet": (False, False, "step", False, "aicad.kits.sheet.kernel.fab_sheet"),
        "cut": (False, False, "step", False, "aicad.kits.cut.kernel.fab_cut"),
        "wire": (False, False, "step", False, "aicad.kits.cut.kernel.fab_wire"),
        "timber": (True, False, None, False, "aicad.kits.framing.kernel.fab_timber"),
        "wood": (False, False, "step", False, "aicad.kits.wood.kernel.fab_wood"),
        "board": (False, False, "step", False, "aicad.kits.framing.kernel.fab_boards"),
        "wound": (False, False, "step", False, None),
        "sewn": (False, False, "step", False, "aicad.kits.sewn.kernel.fab_sewn"),
        "none": (None, False, None, False, None),
    }


def test_each_lints_module_implements_its_process_lints():
    from aicad.kernel.lint import body_lints

    core = {"thin-wall", "potential-overhang", "exceeds-build-volume", "hole-edge"}  # kernel.lint's own
    for kind, p in processes().items():
        own = set(p.lints) - core
        if p.lints_module is None:
            assert not own, kind
            continue
        module = importlib.import_module(p.lints_module)
        assert set(module.CODES) <= own, kind  # a turned part runs the cnc drilled-hole lints too
        for code in module.CODES:
            assert callable(module.lint(code)) and body_lints()[code] is not None
        assert all(processes_of(lints()[code]) is None or kind in processes_of(lints()[code]) for code in p.lints), kind


def test_each_settings_section_has_a_settings_class_and_is_a_section():
    for kind, p in processes().items():
        if p.settings is None:
            continue
        assert p.settings in section_names(), kind
        assert p.settings in sections(), kind


def test_each_process_pack_has_the_pack_interface():
    for kind, p in processes().items():
        if p.pack is None:
            continue
        module = importlib.import_module(p.pack)
        assert isinstance(module.INDEX, str) and module.INDEX.endswith(".md"), kind
        assert module.README and all(len(row) == 2 for row in module.README), kind
        assert callable(module.pack), kind


def test_colours_come_from_the_registry():
    from aicad.kernel.xcaf import process_colours

    hues = process_colours()
    assert {k: hues[k] for k in processes()} == {k: p.colour for k, p in processes().items()}
    assert hues["cnc"] == hues["self"] == "#4A78A8" and hues["fdm"] == hues["sls"] == hues["sla"] == "#E8892B"
    assert hues["none"] == "#9A9A9A"


def test_is_printed_reads_the_registry_and_refuses_nothing():
    assert [k for k in KINDS if is_printed(k)] == ["fdm", "sls", "sla"]
    assert not is_printed("laser") and not is_printed(None) and not is_printed(3)


def _part(kind: str, shop: str | None):
    attrs = {"process": kind, "build": lambda self: None}
    if shop is not None:
        attrs["shop"] = shop
    return type("P", (Part,), attrs)()


@given(st.sampled_from(KINDS), st.sampled_from((None, "self", "send-out")))
def test_machined_and_the_part_file_follow_the_registry(kind, shop):
    part, profile = _part(kind, shop), Profile()
    entry = processes()[kind]
    expected = entry.machined if entry.machined is not None else shop == "self"
    assert machined(part, profile) is expected
    assert part_file_of(part, profile) == ("step" if expected else entry.part_file)


def test_the_allowable_and_scopable_lints_come_from_the_registry():
    """Registry leftovers (2026-10-28): `diagnostics.allowable()` holds every process's lints and `scopable()` each
    process's `scopable`, read off `PROCESSES`; a process's scopable lints are its own."""
    from aicad.diagnostics import allowable, scopable

    assert len(allowable()) == len(set(allowable()))
    for kind, p in processes().items():
        assert set(p.lints) <= set(allowable()), kind
        assert set(p.scopable) <= set(p.lints) and set(p.scopable) <= set(scopable()), kind
    assert "cnc-setups" not in scopable() and "sheet-unfold" not in scopable()  # the whole part's


def test_every_registry_hook_names_a_function():
    from aicad.process import named

    for kind, p in processes().items():
        for hook in (p.blank, p.part_check):
            if hook is not None:
                assert callable(named(hook)), (kind, hook)
    assert {k for k, p in processes().items() if p.part_check} == {"mould", "cast", "forge", "wood", "gear"}
    assert {k: p.unframed for k, p in processes().items() if p.unframed != "printed"} == {"mould": "moulded"}


def test_the_processes_of_plan_rev_2_item_10():
    """Profile cutting (`cut`): its `[cut]` section, its four lints and hole-edge, the face and hole ones scopable,
    a made row from its STEP and its BOM blank, and its own folder of the fab pack (`cut.md`, `cut/`); sewn textile
    (`sewn`) the same with its two."""
    cut = processes()["cut"]
    assert (cut.settings, cut.lints_module, cut.blank) == ("cut", "aicad.kits.cut.kernel.cut_lints",
                                                           "aicad.kits.cut.kernel.cut_lints:blank")
    assert cut.lints == ("cut-profile", "cut-small-hole", "cut-thickness", "cut-stock", "hole-edge")
    assert cut.scopable == ("cut-profile", "cut-small-hole", "hole-edge")
    assert lints()["cut-profile"].level == "error" and lints()["cut-stock"].level == "info"
    # sewn textile (`sewn`): its `[sewn]` section, its two lints (neither flags a feature: the pattern is the whole
    # panel's) and hole-edge, a made row from its STEP and its BOM blank, and `sewn.md` and `sewn/`
    sewn = processes()["sewn"]
    assert (sewn.settings, sewn.lints_module, sewn.blank) == ("sewn", "aicad.kits.sewn.kernel.sewn_lints",
                                                              "aicad.kits.sewn.kernel.sewn_lints:blank")
    assert sewn.lints == ("sewn-stock", "sewn-width", "hole-edge") and sewn.scopable == ("hole-edge",)
    assert lints()["sewn-stock"].level == "info" and lints()["sewn-width"].level == "warning"
