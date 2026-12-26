"""`aicad help <Name>` (probe FINDINGS quick fix 6): any exported name prints its signature, docstring and, for a
dataclass, its fields with their types and defaults, so an agent no longer reads them through Python's `inspect`
(four probe runs did: "found but didn't answer" 2, 6 and 7). `aicad help api`'s header says so."""
import subprocess
import sys

import pytest

from aicad.cli import main
from aicad.help.pages import TOPICS, api_text


def _help(capsys, *args) -> tuple[int, str, str]:
    code = main(["help", *args])
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_a_class_by_its_kit_name_prints_signature_docstring_and_methods(capsys):
    code, out, err = _help(capsys, "mech.Swing")
    assert code == 0 and not err
    lines = out.splitlines()
    assert lines[0].startswith("mech.Swing  (from aicad.kits import mech")
    assert "class Swing(part, about, range, *, at=None, carried=(), rides=())" in lines
    assert "`turns(self, swing)` proves the range" in out  # its docstring
    assert any(line.startswith("  to(angle)") and "reach(..., at=)" in line for line in lines)  # its methods


def test_a_dataclass_by_its_bare_name_lists_its_fields_with_types_and_defaults(capsys):
    code, out, _ = _help(capsys, "BallBearingSpec")
    assert code == 0
    lines = out.splitlines()
    assert lines[0].startswith("mech.BallBearingSpec  (from aicad.kits import mech)")  # the mech kit's (open core O5)
    assert "fields:" in lines
    assert "  name: str (required)" in lines
    assert "  bore: Quantity (required)" in lines
    assert "  shaft_shoulder: Quantity | None = None" in lines
    assert not any(line.startswith("  kind:") for line in lines)  # not a constructor argument (init=False)


def test_source_names_the_form_a_card_value_takes(capsys):
    """The orrery and the router baseline introspected `Source` and `sourced` to write their own spec values."""
    code, out, _ = _help(capsys, "Source")
    assert code == 0
    assert out.startswith("Source  (from aicad.cards import Source")
    for line in ("  title: str (required)", "  where: str (required)", "  kind: str (required)",
                 "  note: str | None = None"):
        assert line in out.splitlines(), line
    assert "SOURCE_KINDS" in out


def test_a_function_prints_its_signature(capsys):
    code, out, _ = _help(capsys, "reach")
    assert code == 0
    # R2 Task 9: out= after without= (the ways the parts left out come off); R2 fix H2: empty= after out= (holes no
    # screw is in)
    assert "def reach(holes, tool=None, room=None, *, at=None, without=None, out=None, empty=None, desk=True," in out


def test_a_long_signature_wraps_under_120_characters(capsys):
    code, out, _ = _help(capsys, "mech.drives_ok")
    assert code == 0
    assert out.splitlines()[1].startswith("def drives_ok(motor, load, *, accel, speed,")
    assert max(len(line) for line in out.splitlines()) <= 120


def test_a_catalog_value_lists_its_values_and_nested_paths(capsys):
    """The SCARA found NEMA17.torque.holding by dir(): an instance's page shows its values, a nested one by path."""
    code, out, _ = _help(capsys, "mech.NEMA17")
    assert code == 0
    assert "a NemaSpec (aicad help mech.NemaSpec: what each field means)" in out
    assert "  flange = 42.3mm" in out.splitlines()
    assert any(line.startswith("  torque.holding = 0.48N·m (0.35 to 0.5N·m)") for line in out.splitlines()), out


def test_a_method_by_its_dotted_path(capsys):
    code, out, _ = _help(capsys, "mech.Swing.to")
    assert code == 0
    assert out.splitlines()[1] == "def to(self, angle)"
    assert "for `reach(..., at=)`" in out


def test_a_module_prints_its_docstring_and_names(capsys):
    code, out, _ = _help(capsys, "mech")
    assert code == 0
    assert out.startswith("mech  (from aicad.kits import mech)")
    assert "names: " in out and "Swing" in out


def test_any_case_finds_a_name_spelt_once(capsys):
    code, out, _ = _help(capsys, "swing")
    assert code == 0 and out.startswith("mech.Swing  (from aicad.kits import mech")


def test_a_name_exported_twice_for_two_things_prints_both(capsys):
    code, out, _ = _help(capsys, "hex_key")
    assert code == 0
    assert out.startswith("hex_key names 2 things: hex_key (from aicad import hex_key), parts.hex_key (from "
                          "aicad.parts import hex_key)")
    assert "def hex_key(size=None, room=None)" in out


def test_an_unknown_name_is_a_usage_error_naming_close_names_and_the_search(capsys):
    code, out, err = _help(capsys, "Swnig")
    assert code == 2 and not out
    assert err.startswith("aicad help: Swnig is no help topic and no exported name; did you mean mech.Swing, wing.Wing, mech.Sling? "
                          "Search every page: aicad help --find Swnig.")
    assert "topics: " + ", ".join(name for name, _, _ in TOPICS) in err


def test_a_skill_name_keeps_its_hint(capsys):
    code, _, err = _help(capsys, "building-mechanisms")
    assert code == 2 and "is a skill, not a help topic: aicad skill building-mechanisms" in err


def test_help_api_says_names_have_pages():
    head = "\n".join(api_text().splitlines()[:3])
    assert "aicad help <name>" in head and "aicad help mech.Swing" in head


def test_names_pages_never_load_the_kernel():
    code = ("import sys; from aicad.help.names import name_text; "
            "[name_text(n) for n in ('mech.Swing', 'BallBearingSpec', 'Source', 'reach', 'mech.NEMA17', 'mech')]; "
            "print('OCP' in sys.modules, any(m.startswith('aicad.kernel') for m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True).stdout
    assert out.split() == ["False", "False"]


@pytest.mark.parametrize("name", ["features", "api", "project"])
def test_topics_still_print_their_pages(name, capsys):
    from aicad.help.pages import topic_text

    code, out, _ = _help(capsys, name)
    assert code == 0 and out == topic_text(name) + "\n"


def test_a_docstring_that_points_at_its_module_shows_the_module_docstring():
    """The depth probes' lamp: `aicad help mech.Linkage` said "the module docstring", which help didn't show."""
    from aicad.cli import main

    import contextlib
    import io

    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        main(["help", "mech.Linkage"])
    assert "the module docstring (aicad.kits.mech.linkage):" in out.getvalue()
    assert "Planar linkages" in out.getvalue()


def test_every_name_the_help_offers_as_an_example_resolves():
    """The index's, `help api`'s, the CLI's and help_names' own examples of `aicad help <name>` each print a page
    (open core O5: `parts.NEMA17` moved to `mech.NEMA17` with the mech kit's catalogue)."""
    import re
    from pathlib import Path

    from aicad.help.names import name_text
    from aicad.help.pages import api_text, help_index_text

    src = Path(__file__).resolve().parents[1] / "src" / "aicad"
    texts = [api_text(), help_index_text(), (src / "cli" / "__init__.py").read_text(encoding="utf-8"),
             (src / "help" / "names.py").read_text(encoding="utf-8")]
    named = {n for t in texts for n in re.findall(r"aicad help ([A-Za-z_][\w]*\.[\w.]*\w)", t)}
    named |= {"mech.NEMA17", "mech.NEMA17.torque"}
    assert "mech.NEMA17" in named and not any(n.startswith("parts.") for n in named), named
    for name in sorted(named):
        assert name_text(name), name
