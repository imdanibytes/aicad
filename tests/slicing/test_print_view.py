"""The picture a resin printer shows of a file: the print on its plate, drawn from the layers, on stacks known by hand."""
import io
import zipfile

import numpy as np
import pytest
from PIL import Image

from aicad.kits.slicing.laid_layers import read_pictures
from aicad.kits.slicing.print_view import PRINT, with_views
from tests.slicing.by_hand import sl1


def views(pictures, mirror=(0, 0)) -> list:
    data = sl1([p * 255 for p in pictures], 1.0, 0.5, mirror=mirror)
    with zipfile.ZipFile(io.BytesIO(with_views(data, read_pictures(data), "a part"))) as archive:
        assert sorted(archive.namelist())[:2] == ["config.ini", "part00000.png"]  # what was there still is
        return [np.array(Image.open(io.BytesIO(archive.read(f"thumbnail/thumbnail{s}.png")))) for s in ("400x300", "200x125")]


def drawn(view) -> np.ndarray:
    """The dots the print is drawn on: as blue as `PRINT`, in any light."""
    shade = view / np.maximum(view.max(axis=2, keepdims=True), 1)
    return (np.abs(shade - PRINT / PRINT.max()) < 0.04).all(axis=2) & (view.max(axis=2) > 90)


def test_a_small_print_stands_on_its_plate_and_does_not_fill_the_picture():
    low = np.zeros((120, 200))
    low[50:70, 90:110] = 1
    for view, size in zip(views([low] * 10), ((300, 400, 3), (125, 200, 3))):
        rows, columns = np.nonzero(drawn(view))
        assert view.shape == size and 0.1 < drawn(view).mean() < 0.5
        assert np.ptp(rows) < 0.8 * size[0] and np.ptp(columns) < 0.8 * size[1]
        assert tuple(view[0, 0]) != (255, 255, 255)


@pytest.mark.parametrize("mirror", [(0, 0), (1, 0), (0, 1), (1, 1)])
def test_a_print_is_shown_as_the_plate_has_it_however_its_pictures_lie(mirror):
    """A post on the left of a foot is drawn on the left."""
    foot, post = np.zeros((120, 200)), np.zeros((120, 200))
    foot[50:70, 60:140] = 1
    post[50:70, 60:75] = 1
    stored = [p[::-1 if mirror[1] else 1, ::-1 if mirror[0] else 1] for p in [foot] * 3 + [post] * 20]
    rows, columns = np.nonzero(drawn(views(stored, mirror)[0]))
    assert columns[rows < np.quantile(rows, 0.3)].max() < (columns.min() + columns.max()) / 2


def test_an_empty_file_is_drawn_as_an_empty_plate():
    [large, _] = views([np.zeros((120, 200))] * 2)
    assert not drawn(large).any()
