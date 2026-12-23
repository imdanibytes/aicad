"""A name aicad's last release gave kits (`released_names.json`, recorded by `tools/released_names.py`) is there still, or
the unreleased changelog says under Removed or Changed what replaced it: a kit's author reads it there."""
import json

import pytest

from tools import changelog
from tools.released_names import RECORD, REPO, names

RELEASED = json.loads(RECORD.read_text(encoding="utf-8"))


@pytest.mark.parametrize("module", sorted(RELEASED))
def test_a_released_name_stays_or_its_removal_is_said(module):
    lost = set(RELEASED[module]) - set(names(REPO / "src").get(module, ()))
    said = changelog.unreleased(REPO)
    silent = sorted(n for n in lost if f"`{module}.{n}`" not in said)
    assert not silent, f"{module} no longer gives {', '.join(silent)}: say what replaced each, as `{module}.<name>`, " \
                       "under ### Removed in your file in changes/"
