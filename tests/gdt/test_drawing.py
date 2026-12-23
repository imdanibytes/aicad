"""Datums and tolerance frames on a part's drawing (ISO 1101)."""
import pytest

from aicad import build
from aicad.kits.gdt import GeoTolerance
from aicad.kits.gdt.kernel.tolerance_frames import frame_text
from tests.gdt.rigs import Base


@pytest.mark.parametrize("kind, to, mmc, shift, on_round, text", [
    ("position", ("A", "B"), True, 0.0, True, "│⌖│⌀0.1Ⓜ Ⓐ│A│B│"),
    ("position", ("A",), False, 0.0, False, "│⌖│0.1│A│"),
    ("profile", ("A-B", "C"), False, -0.02, False, "│⌓│0.1 UZ-0.02│A-B│C│"),
    ("flat", (), False, 0.0, False, "│⏥│0.1│"),
])
def test_a_frame_reads_as_the_standard_has_it(kind, to, mmc, shift, on_round, text):
    got = frame_text(GeoTolerance(kind, None, 0.1, to, mmc, shift), on_round)
    assert got.replace(" Ⓐ", "Ⓐ") == text.replace(" Ⓐ", "Ⓐ")


def test_the_drawing_of_a_part_says_its_datums_and_tolerances():
    from aicad.drawing.kernel.drawing import part_drawing

    built = build(Base(), checks=False)
    sheet, _ = part_drawing(built, "base", built.profile)
    said = [r["text"] for r in sheet.auto if r.get("datum") or r.get("tolerance")]
    assert "│A│" in said and "A1 │B│ axis of ⌀20" in said
    assert "A1 │⊥│⌀0.02Ⓐ│A│" in [s.replace(" Ⓐ", "Ⓐ") for s in said]
    assert any("Ⓜ" in s and s.endswith("│A│B│") for s in said)
