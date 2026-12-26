"""The picture a resin printer shows of a file before it prints (`with_views`): the print standing on its plate, supports and all, drawn
from the file's own layers.

Left out, UVtools puts in the first layer cut to its own edges, a white block, and any part looks as big as the plate. Pure Python and
numpy."""
import io
import zipfile

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

from aicad.kits.slicing.laid_layers import PictureRead, lit_pictures

SIZES = (400, 300), (200, 125)  # dots: the large picture a printer shows, and the one in its list
FINE = 220  # blocks along the longest side of the print, as it is drawn
OVER = 2  # drawn this many times as large, and brought down
FILLS, WORDS = 0.72, 0.13  # shares of a picture: what the print fills, at most, and what the words under it take
TURN, RISE = np.radians(35), np.radians(28)  # where it is looked at from: right of the front, and above
RIGHT = np.array((np.cos(TURN), np.sin(TURN), 0.0))
AWAY = np.array((-np.sin(TURN) * np.cos(RISE), np.cos(TURN) * np.cos(RISE), -np.sin(RISE)))
UP = np.cross(RIGHT, AWAY)
LIGHT = np.array((0.1, -0.6, 0.8)) / np.linalg.norm((0.1, -0.6, 0.8))
BACK, PLATE, LINES, INK, PRINT = (24, 27, 33), (44, 49, 58), (74, 82, 95), (235, 235, 235), np.array((120, 175, 240))


def _blocks(read: PictureRead) -> tuple:
    """The print in blocks, `(z, y, x)`, the size of one (mm), and the corner of the first on the plate (x, y; mm)."""
    some = sorted({*np.linspace(0, len(read.names) - 1, min(len(read.names), FINE)).astype(int).tolist()})
    boxes = np.array([(*at, at[0] + cured.shape[1], at[1] + cured.shape[0]) for at, cured, _ in lit_pictures(read, some) if cured.any()])
    if not len(boxes):
        return np.zeros((1, 1, 1), bool), 1.0, (0.0, 0.0)
    (left, upper), (right, lower) = boxes[:, :2].min(axis=0), boxes[:, 2:].max(axis=0)
    wide, deep = (right - left) * read.pixel[0], (lower - upper) * read.pixel[1]
    size = max(wide, deep, len(read.names) * read.layer) / FINE
    tall = max(1, round(len(read.names) * read.layer / size))
    whole = np.zeros((tall, int(deep / size) + 1, int(wide / size) + 1), bool)
    layers = np.minimum(((np.arange(tall) + 0.5) * size / read.layer).astype(int), len(read.names) - 1)
    for block, ((x, y), cured, _) in zip(whole, lit_pictures(read, layers.tolist())):
        rows, columns = np.nonzero(cured > 127)
        block[((rows + y - upper) * read.pixel[1] / size).astype(int), ((columns + x - left) * read.pixel[0] / size).astype(int)] = True
    # as the plate has it, which its pictures may show the other way round
    x = read.size[0] - right * read.pixel[0] if read.mirrored[0] else left * read.pixel[0]
    y = upper * read.pixel[1] if read.mirrored[1] else read.size[1] - lower * read.pixel[1]
    return whole[:, ::1 if read.mirrored[1] else -1, ::-1 if read.mirrored[0] else 1], size, (x, y)


def print_view(read: PictureRead, blocks: tuple, size: tuple, says: str) -> Image.Image:
    """The print's `blocks` on the plate, a line every 10mm, in a picture of that `size`, `says` under it."""
    whole, block, (x0, y0) = blocks
    wide, high = (v * OVER for v in size)
    ends = np.array([(x, y, z) for x in (0, whole.shape[2]) for y in (0, whole.shape[1]) for z in (0, whole.shape[0])]) * block + (x0, y0, 0)
    flat = np.column_stack((ends @ RIGHT, ends @ UP))
    middle = (flat.min(axis=0) + flat.max(axis=0)) / 2
    scale = FILLS * min(wide / np.ptp(flat[:, 0]), high * (1 - WORDS) / np.ptp(flat[:, 1]))

    def seen(points) -> np.ndarray:
        points = np.asarray(points, float)
        return np.column_stack((wide / 2 + (points @ RIGHT - middle[0]) * scale, high * (1 - WORDS) / 2 - (points @ UP - middle[1]) * scale))
    picture = Image.new("RGB", (wide, high), BACK)
    draw, (across, down) = ImageDraw.Draw(picture), read.size
    draw.polygon([tuple(p) for p in seen([(0, 0, 0), (across, 0, 0), (across, down, 0), (0, down, 0)])], fill=PLATE)
    for a, b in [((v, 0, 0), (v, down, 0)) for v in np.arange(0, across + 0.1, 10)] + [((0, v, 0), (across, v, 0)) for v in np.arange(0, down, 10)]:
        draw.line([tuple(p) for p in seen([a, b])], fill=LINES, width=OVER)
    drawn = _shaded(np.array(picture), whole, block, (x0, y0), seen, scale)
    picture = Image.fromarray(drawn).resize(size, Image.Resampling.LANCZOS)
    ImageDraw.Draw(picture).text((size[0] / 2, size[1] * (1 - WORDS / 2)), says, INK, ImageFont.load_default(max(10, size[1] // 18)), anchor="mm")
    return picture


def _shaded(picture: np.ndarray, whole: np.ndarray, block: float, corner: tuple, seen, scale: float) -> np.ndarray:
    """The outer blocks laid over the `picture`, the nearest last, each as light as it faces `LIGHT`."""
    padded = np.pad(whole, 2)
    z, y, x = np.nonzero(padded & ~ndimage.binary_erosion(padded))
    soft = ndimage.gaussian_filter(padded.astype(np.float32), 1.2)
    faces = -np.column_stack([ndimage.sobel(soft, axis)[z, y, x] for axis in (2, 1, 0)])
    faces /= np.maximum(np.linalg.norm(faces, axis=1), 1e-9)[:, None]
    light = 0.4 + 0.6 * np.clip(faces @ LIGHT, 0, 1)
    points = (np.column_stack((x, y, z)) - 1.5) * block + (*corner, 0.0)
    order = np.argsort(-(points @ AWAY), kind="stable")
    at, colours = np.floor(seen(points[order])).astype(int), (PRINT * light[order, None]).astype(np.uint8)
    reach = np.arange(-(r := int(np.ceil(0.75 * block * scale))), r + 1)
    aside = np.array([(i, j) for i in reach for j in reach])
    spots = (at[:, None] + aside).reshape(-1, 2)
    kept = ((spots >= 0) & (spots < picture.shape[1::-1])).all(axis=1)
    picture[spots[kept, 1], spots[kept, 0]] = np.repeat(colours, len(aside), axis=0)[kept]
    return picture


def with_views(data: bytes, read: PictureRead, says: str) -> bytes:
    """The SL1 file `data`, which `read` is of, with its pictures for the printer in it."""
    out, blocks = io.BytesIO(), _blocks(read)
    out.write(data)
    with zipfile.ZipFile(out, "a") as archive:
        for size in SIZES:
            held = io.BytesIO()
            print_view(read, blocks, size, says).save(held, "PNG")
            archive.writestr(f"thumbnail/thumbnail{size[0]}x{size[1]}.png", held.getvalue())
    return out.getvalue()


__all__ = ["print_view", "with_views"]
