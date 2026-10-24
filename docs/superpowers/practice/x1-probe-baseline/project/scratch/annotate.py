"""Number an aicad render by hand: each part's pixels found by diffing a --highlight render (its faces red)
against the plain one, a numbered callout at a free spot, a leader to the part, a legend beside it.

usage: python annotate.py spec.json out.png
spec: {"base": png, "title": str, "subtitle": str, "steps": [{"n": "1", "label": str, "hl": png | [png..]}],
       "notes": [str]}
"""
import json
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont


def font(size, bold=False):
    for f in (["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"] if bold else []) + [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def mask(base, hl):
    a = np.asarray(base.convert("RGB")).astype(int)
    b = np.asarray(Image.open(hl).convert("RGB")).astype(int)
    diff = np.abs(a - b).sum(axis=2) > 40
    red = (b[:, :, 0] > 150) & (b[:, :, 1] < 90) & (b[:, :, 2] < 90)
    return diff & red


def main(spec_path, out):
    spec = json.load(open(spec_path))
    base = Image.open(spec["base"]).convert("RGB")
    W, H = base.size
    occupied = np.asarray(base.convert("L")) < 235   # drawn pixels (the background is light grey)
    legend_w = 640
    img = Image.new("RGB", (W + legend_w, max(H, 120 + 30 * len(spec["steps"]) + 40 * len(spec.get("notes", [])))),
                    "white")
    img.paste(base, (0, 0))
    d = ImageDraw.Draw(img)
    f_n, f_l, f_t = font(17, True), font(15), font(20, True)
    taken = []
    hidden = []
    for st in spec["steps"]:
        hls = st["hl"] if isinstance(st["hl"], list) else [st["hl"]]
        if not hls:
            continue
        m = None
        for h in hls:
            mm_ = mask(base, h)
            m = mm_ if m is None else (m | mm_)
        ys, xs = np.nonzero(m)
        if len(xs) < 30:
            hidden.append(st["n"])
            st["_hidden"] = True
            continue
        # anchor: the part pixel nearest the part's pixel centroid
        cx, cy = xs.mean(), ys.mean()
        i = np.argmin((xs - cx) ** 2 + (ys - cy) ** 2)
        ax, ay = int(xs[i]), int(ys[i])
        # callout: search rings outward for a free disc (no drawing, no other callout)
        best = None
        for r in range(40, 400, 10):
            for k in range(36):
                t = k * np.pi / 18
                px, py = int(ax + r * np.cos(t)), int(ay + r * np.sin(t))
                if not (18 < px < W - 18 and 40 < py < H - 18):
                    continue
                y0, y1, x0, x1 = py - 16, py + 16, px - 16, px + 16
                if occupied[y0:y1, x0:x1].any():
                    continue
                if any((px - qx) ** 2 + (py - qy) ** 2 < 40 ** 2 for qx, qy in taken):
                    continue
                best = (px, py)
                break
            if best:
                break
        if best is None:
            best = (ax, ay)
        px, py = best
        taken.append(best)
        d.line([(ax, ay), (px, py)], fill=(200, 30, 30), width=2)
        d.ellipse([ax - 3, ay - 3, ax + 3, ay + 3], fill=(200, 30, 30))
        d.ellipse([px - 15, py - 15, px + 15, py + 15], fill=(255, 255, 255), outline=(200, 30, 30), width=2)
        tw = d.textlength(st["n"], font=f_n)
        d.text((px - tw / 2, py - 11), st["n"], font=f_n, fill=(200, 30, 30))
    x0 = W + 16
    d.text((x0, 16), spec["title"], font=f_t, fill="black")
    y = 46
    for line in spec.get("subtitle", "").split("\n"):
        d.text((x0, y), line, font=f_l, fill=(80, 80, 80))
        y += 20
    y += 10
    for st in spec["steps"]:
        if st.get("nolegend"):
            continue
        lab = st["n"].rjust(2) + "  " + st["label"] + ("  (hidden in this view)" if st.get("_hidden") else "")
        d.text((x0, y), lab, font=f_l, fill="black")
        y += 22
    y += 10
    for n in spec.get("notes", []):
        d.text((x0, y), n, font=f_l, fill=(80, 80, 80))
        y += 20
    img.save(out)
    print(out, "hidden:", hidden)


if __name__ == "__main__":
    main(*sys.argv[1:])
