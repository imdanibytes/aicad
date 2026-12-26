"""The file a resin printer reads, where PrusaSlicer can't write its form: UVtools', read back. UVtools is stood in for, and then asked."""
import shutil
import subprocess
import zipfile
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image

from aicad.analysis.program import Program, ProgramError, ProgramRun
from aicad.kits.slicing.laid_layers import pictures_apart, read_pictures
from aicad.kits.slicing.slicer_ask import SlicedPart, printer_file, sliced
from tests.slicing.by_hand import sl1
from tests.slicing.test_prusaslicer import Tee, printed

NOTES = "PRINTER_MODEL_SATURN2\\nFILEFORMAT_ENCRYPTED.CTB\\nSTART_CUSTOM_VALUES"
DARK = np.zeros((40, 60))
LIT = DARK.copy()
LIT[10:20, 10:30] = 255
SLICE = sl1([LIT, LIT], 0.05, 0.1)


def asked(notes=NOTES, lies="landscape"):
    ask = SimpleNamespace(resin=True, size=(20, 10, 9), config=SimpleNamespace(keys={"printer_notes": notes, "display_orientation": lies}))
    return printer_file(ask, SlicedPart(SLICE, "sl1", None, 0, 0, 0, 0, False, "pillars"))


def uvtools(monkeypatch, back=SLICE, writes=True):
    def do(self, command, *args):
        *_, source, form, out = args
        if form == "auto":  # left out, it would show a white block
            assert "thumbnail/thumbnail400x300.png" in zipfile.ZipFile(self.folder / source).namelist()
        if writes:
            (self.folder / out).write_bytes(b"as the printer has it" if form == "auto" else back)
        return "Done"
    monkeypatch.setattr(Program, "found", lambda self, command=None: "by hand")
    monkeypatch.setattr(Program, "version", property(lambda self: "7.1.2"))
    monkeypatch.setattr(ProgramRun, "do", do)


def test_the_form_its_notes_name_is_written_and_read_back(monkeypatch):
    uvtools(monkeypatch)
    assert asked() == (b"as the printer has it", "ctb", True)
    assert asked("") == asked("FILEFORMAT_SL1") == (SLICE, "sl1", True)


@pytest.mark.parametrize("back", [[LIT, DARK], [LIT], [LIT, np.roll(LIT, 1)], [LIT, LIT * 0.9]])
def test_a_file_that_comes_back_another_is_refused(monkeypatch, back):
    uvtools(monkeypatch, sl1(back, 0.05, 0.1))
    with pytest.raises(ProgramError, match="layers whose picture is not the one sliced: 1"):
        asked()


def test_a_screen_whose_pictures_lie_on_their_side_is_refused():
    with pytest.raises(ProgramError, match="display_orientation = landscape"):
        asked(lies="portrait")


def test_a_file_not_written_is_told(monkeypatch):
    uvtools(monkeypatch, writes=False)
    with pytest.raises(ProgramError, match="wrote no encrypted.ctb"):
        asked()


def test_a_grey_rounded_by_one_is_the_same_picture():
    faint = LIT.copy()
    faint[5, 5] = 1  # dark in the other, whose lit part is smaller by it
    assert pictures_apart(read_pictures(sl1([faint, LIT], 0.05, 0.1)), read_pictures(SLICE)) == 0
    assert pictures_apart(read_pictures(SLICE), read_pictures(sl1([LIT - (LIT > 0), LIT], 0.05, 0.1))) == 0


@pytest.mark.skipif(shutil.which("UVtoolsCmd") is None or shutil.which("prusa-slicer") is None, reason="needs UVtools and PrusaSlicer")
def test_uvtools_itself_keeps_every_picture_and_the_one_the_printer_shows(tmp_path):
    printing, _ = printed(Tee, process="sla", material="resin_tough")
    ask = replace(printing.ask, config=printing.ask.config.but(printer_notes=NOTES, display_orientation="landscape"))
    data, suffix, read = printer_file(ask, sliced(ask))
    assert (suffix, read) == ("ctb", True) and data[:4] == bytes.fromhex("0701fd12")
    (tmp_path / "tee.ctb").write_bytes(data)
    subprocess.run(["UVtoolsCmd", "--no-progress", "extract", "tee.ctb", "out"], cwd=tmp_path, check=True, capture_output=True)
    shown = np.array(Image.open(tmp_path / "out/Thumbnail0.png").convert("RGB")).astype(int)
    assert shown.shape == (300, 400, 3) and (shown.max(axis=2) > 250).mean() < 0.05
    assert 0.05 < (shown[..., 2] - shown[..., 0] > 60).mean() < 0.5  # the print, blue on a dark plate
