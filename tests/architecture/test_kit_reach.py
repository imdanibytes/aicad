"""What each built-in kit imports beyond the modules aicad keeps for kits (`aicad/kit/public.txt`): recorded for each in
`kit_reach.json`, and it may only go down. A kit at 0 could be released on its own; the mech and cnc kits are the core
in all but name."""
import json
from pathlib import Path

import pytest

from aicad.kit import builtin, installed
from aicad.kit.contract import _is_module, beyond, gone, public, sources

REACH = Path(__file__).with_name("kit_reach.json")


def test_every_public_module_is_there():
    assert not [m for m in public() if not _is_module(m)]


@pytest.mark.parametrize("name", sorted(json.loads(REACH.read_text(encoding="utf-8"))))
def test_a_kit_reaches_no_further_into_aicad(name):
    found, most = beyond(sources(installed()[name])), json.loads(REACH.read_text(encoding="utf-8"))[name]
    assert len(found) <= most, f"{name} imports {len(found)} modules aicad does not keep for kits ({most} recorded): " \
                               f"use a public one, or propose it for aicad/kit/public.txt: {', '.join(found)}"
    assert len(found) == most, f"{name} is down to {len(found)}: record it in kit_reach.json"


def test_every_built_in_kit_is_recorded():
    assert set(json.loads(REACH.read_text(encoding="utf-8"))) == {n for n in installed() if builtin(n)}


def test_what_reaches_beyond_is_found(tmp_path):
    kit = tmp_path / "kiln.py"
    kit.write_text("import aicad.core.units\nfrom aicad.kernel import members\nfrom aicad.kernel.faces import _props, volume\n"
                   "from aicad.kits.mech import Slide\nimport numpy\n", encoding="utf-8")
    assert beyond([kit]) == {"aicad.kernel.members": ["kiln.py:2"], "aicad.kernel.faces._props": ["kiln.py:3"]}


def test_a_name_this_aicad_lacks_is_found(tmp_path):
    kit = tmp_path / "kiln.py"
    kit.write_text("from aicad.kit import Kit, no_such\nfrom aicad.core.no_module import x\nfrom aicad import Part, mm\n",
                   encoding="utf-8")
    assert gone([kit]) == {"aicad.core.no_module.x": ["kiln.py:2"], "aicad.kit.no_such": ["kiln.py:1"]}
