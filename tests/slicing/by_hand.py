"""Sliced files written by hand for the tests: a G-code of straight beads, and a resin printer's archive of pictures."""
import io
import zipfile

import numpy as np
import shapely
from PIL import Image

WIDE, HIGH, THICK = 0.4, 0.2, 1.75  # mm: a bead, a layer, the filament


def gcode(layers, said=None, kinds=None) -> str:
    """`layers`, `[(top, {TYPE: a region})]`, each filled with beads along x, as PrusaSlicer writes them."""
    out, pushed = ["M83", "G1 E-1"], -1.0
    out.append("G1 E1")
    pushed += 1
    for top, regions in layers:
        out.append(f"G1 Z{top:g}")
        for kind, region in regions.items():
            out += [f";TYPE:{kind}", f";WIDTH:{WIDE}", f";HEIGHT:{HIGH}"]
            x0, y0, x1, y1 = region.bounds
            for y in np.arange(y0 + WIDE / 2, y1, WIDE):
                row = region.intersection(shapely.LineString([(x0 - 1, y), (x1 + 1, y)]))
                for line in getattr(row, "geoms", [row]):
                    if line.length > WIDE:
                        (a, _), (b, _) = line.coords
                        a, b = a + WIDE / 2, b - WIDE / 2
                        push = (b - a) * WIDE * HIGH / (np.pi * THICK**2 / 4)
                        pushed += push
                        out += [f"G1 X{a:.4f} Y{y:.4f}", f"G1 X{b:.4f} Y{y:.4f} E{push:.6f}"]
    return "\n".join([*out, f"; filament used [mm] = {pushed if said is None else said:.2f}",
                      "; estimated printing time (normal mode) = 1h 2m 3s"]) + "\n"


def stack(section, tall: float) -> list:
    """`gcode`'s layers of a part whose section is `section(z)`, `{TYPE: region}`."""
    tops = np.arange(1, round(tall / HIGH) + 1) * HIGH
    return [(float(top), section(top - HIGH / 2)) for top in tops]


def sl1(pictures, layer: float, dot: float, upright: bool = False, mirror=(0, 0)) -> bytes:
    """An archive of `pictures`, arrays of 0 to 255 as they are stored."""
    out, dots = io.BytesIO(), pictures[0].shape[::-1]
    size = [n * dot for n in dots]
    lit = sum(float(p.sum()) for p in pictures) / 255 * dot * dot * layer / 1000
    across = (dots[::-1], size[::-1]) if upright else (dots, size)
    with zipfile.ZipFile(out, "w") as archive:
        for i, picture in enumerate(pictures):
            held = io.BytesIO()
            Image.fromarray(picture.astype(np.uint8)).save(held, "PNG")
            archive.writestr(f"part{i:05d}.png", held.getvalue())
        archive.writestr("config.ini", f"layerHeight = {layer}\nprintTime = 60\nusedMaterial = {lit}\n")
        archive.writestr("prusaslicer.ini", "".join(f"{k} = {v}\n" for k, v in {
            "display_pixels_x": across[0][0], "display_pixels_y": across[0][1], "display_width": across[1][0],
            "display_height": across[1][1], "display_orientation": "portrait" if upright else "landscape",
            "display_mirror_x": mirror[0], "display_mirror_y": mirror[1]}.items()))
    return out.getvalue()
