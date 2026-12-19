"""M2d final review (C1, C2): the skills' numbers labelled "from the
standard" are checked against the standard, not only labelled.

Oracles, written here from the standards themselves:
- EN 1092-1, PN16, DN15 to DN50: D, K, the holes, and the raised face d1 x
  f1, f1 being 2mm up to DN32 and 3mm from DN40;
- ISO 492, normal tolerance class: a radial bearing's outer ring over 18 to
  30mm (a 608's 22mm) is 0 to -9um (the -8um band is 6 to 18mm)."""
import re
from pathlib import Path

import pytest

SKILLS = Path(__file__).parent.parent / "src" / "aicad" / "skills"

# DN: (D, K, holes, hole d, d1, f1)
EN_1092_1_PN16 = {
    15: (95, 65, 4, 14, 45, 2),
    20: (105, 75, 4, 14, 58, 2),
    25: (115, 85, 4, 14, 68, 2),
    32: (140, 100, 4, 18, 78, 2),
    40: (150, 110, 4, 18, 88, 3),
    50: (165, 125, 4, 18, 102, 3),
}


def _flange_rows() -> dict[int, tuple]:
    text = (SKILLS / "working-to-a-standard" / "resources" / "numbers.md").read_text(encoding="utf-8")
    table = text[text.index("EN 1092-1, PN16"):text.index("The weld neck's hub")]
    rows = {}
    for m in re.finditer(r"^\| (\d+) \| (\d+) \| (\d+) \| (\d+) × (\d+) \(M\d+\) \| \d+ \| (\d+) × (\d+) \|", table,
                         re.MULTILINE):
        dn, *values = (int(g) for g in m.groups())
        rows[dn] = tuple(values)
    return rows


def test_the_en_1092_1_pn16_rows_are_the_standards():
    assert _flange_rows() == EN_1092_1_PN16


@pytest.mark.parametrize("dn", sorted(EN_1092_1_PN16))
def test_the_raised_face_height_by_dn(dn):
    assert _flange_rows()[dn][-1] == (2 if dn <= 32 else 3)


@pytest.mark.parametrize("path", ["machining-parts/resources/numbers.md", "machining-parts/resources/decisions.md",
                                  "fitting-parts/resources/decisions.md"])
def test_a_608s_outer_ring_is_0_to_minus_9um(path):
    text = " ".join((SKILLS / path).read_text(encoding="utf-8").split())
    found = re.findall(r"608'?s? outer ring[^0-9]{0,30}(?:22mm, )?0 to −(\d+)µm", text)
    assert found == ["9"], (path, found)
