"""A part built from its saved steps against the same part built cold: a random list of features, edited at random (a size
changed, a feature put in, taken out, two swapped), one cache kept all through. The two must agree on the faces' names, their
places, the volume, or on the refusal's code and words. Every step is saved, so every edit resumes.

    python stress/resume.py [--seconds 50] [--seed 1]"""
import argparse
import random
import time
from collections import Counter

from aicad import Box, Chamfer, Choice, Count, Cylinder, Extrude, Fillet, Holes, Length, Part, Shell, SignedLength, Sketch, mm
from aicad.cache import BuildCache
from aicad.errors import AicadError
from aicad.kernel import timeline as steps
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import faces_of, volume_props

KINDS = ("boss", "pocket", "hole", "grid", "fillet", "chamfer", "slot", "lump", "tilted", "shell")


def draw(rng, n):
    kind = rng.choice(KINDS)
    return dict(kind=kind, x=round(rng.uniform(-22, 22), 2), y=round(rng.uniform(-14, 14), 2),
                r=round(rng.uniform(1.5, 6), 2), h=round(rng.uniform(1, 9), 2), on=rng.randrange(1, 5))


SLOTS = 10
SIGNED = ("x", "y")


class Random(Part):
    """Its features are its parameters, so the cache keys them as it does any design's."""

    __annotations__ = {f"{k}{i}": t for i in range(SLOTS) for k, t in (
        ("kind", Choice("none", *KINDS)), ("on", Count), *((k, SignedLength if k in SIGNED else Length) for k in "xyrh"))}
    vars().update({f"{k}{i}": v for i in range(SLOTS) for k, v in (
        ("kind", "none"), ("on", 1), *((k, 1 * mm) for k in "xyrh"))})

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 12 * mm)
        solids = [self.plate]
        for i in range(SLOTS):
            kind, on, x, y, r, h = (getattr(self, f"{k}{i}") for k in ("kind", "on", *"xyrh"))
            if kind == "none":
                continue
            on, at = solids[on % len(solids)], (x, y)
            top = on.end if isinstance(on, Extrude) else on.top
            if kind == "boss":
                made = Extrude(Sketch.circle(r).on(top, offset=at), h)
                solids.append(made)
            elif kind == "lump":
                made = Box(2 * r, 3 * r, h).at(*at, 11 * mm)
                solids.append(made)
            elif kind == "pocket":
                made = Extrude(Sketch.rect(3 * r, 2 * r).on(self.plate.top, offset=at), h, cut=True)
            elif kind == "slot":
                made = Extrude(Sketch.rect(r, r).on(self.plate.right), 3 * h, cut=True)
            elif kind == "hole":
                made = Holes(r, at=[at]).through(self.plate.top)
            elif kind == "grid":
                made = Holes(r / 2, at=[(at[0] + i * 7 * mm, at[1]) for i in range(-1, 2)]).through(self.plate.top)
            elif kind == "fillet":
                made = Fillet(r / 6, edges_of=top)
            elif kind == "chamfer":
                made = Chamfer(r / 6, edges_of=top)
            elif kind == "shell":
                made = Shell(self.plate.bottom, r / 4)
            else:
                made = Cylinder(r, h).on(top)
                solids.append(made)
            setattr(self, f"f{i}", made)


def edit(rng, recipe, n):
    recipe, how = list(recipe), rng.choice(("size", "size", "size", "in", "in", "out", "swap"))
    if len(recipe) < SLOTS and (how == "in" or len(recipe) < 3):
        recipe.insert(rng.randrange(len(recipe) + 1), draw(rng, n))
    elif how == "out" or len(recipe) == SLOTS:
        recipe.pop(rng.randrange(len(recipe)))
    elif how == "swap":
        i = rng.randrange(len(recipe) - 1)
        recipe[i], recipe[i + 1] = recipe[i + 1], recipe[i]
    else:
        i, what = rng.randrange(len(recipe)), rng.choice(("x", "y", "r", "h", "on"))
        recipe[i] = {**recipe[i], what: draw(rng, n)[what]}
    return tuple(recipe)


def made(recipe):
    return Random(**{f"{k}{i}": v * mm if k in "xyrh" else v for i, f in enumerate(recipe) for k, v in f.items()})


def said(part, cache):
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    try:
        body = evaluate(part, cache).body
    except AicadError as e:
        return "refused", e.code, str(e)
    names = {f.HashCode(2**31 - 1) if hasattr(f, "HashCode") else hash(f): sorted(map(str, t)) for f, t in body.table.faces.items()}
    rows = []
    for f in faces_of(body.shape):
        p = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, p)
        c = p.CentreOfMass()
        rows.append((*(round(v, 3) + 0.0 for v in (p.Mass(), c.X(), c.Y(), c.Z())),))
    return "built", round(volume_props(body.shape).Mass(), 4), sorted(rows), sorted(names.values())


def same(a, b):
    if a[0] != b[0] or a[0] == "refused":
        return a == b
    return abs(a[1] - b[1]) < 1e-3 and a[3] == b[3] and len(a[2]) == len(b[2]) and all(
        abs(x - y) < 5e-3 for p, q in zip(a[2], b[2]) for x, y in zip(p, q))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=50)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    steps.EVERY = 0.0
    resumed, resume = [], steps.Timeline.resume

    def counted(self):
        got = resume(self)
        resumed.append(got is not None)
        return got
    steps.Timeline.resume = counted
    rng, count, until = random.Random(a.seed), Counter(), time.time() + a.seconds
    n = wrong = 0
    while time.time() < until:
        cache, recipe = BuildCache(), tuple(draw(rng, n + i) for i in range(4))
        n += 4
        trail = []
        for _ in range(15):
            warm, cold = said(made(recipe), cache), said(made(recipe), None)
            count[cold[0] if cold[0] == "built" else cold[1]] += 1
            trail.append(recipe)
            if not same(warm, cold):
                wrong += 1
                print("DIFFERENT after", len(trail), "builds:", recipe, "\n   warm", str(warm)[:500], "\n   cold", str(cold)[:500], flush=True)
                break
            n += 1
            recipe = edit(rng, recipe, n)
    print(dict(count), wrong, "different;", sum(resumed), "of", len(resumed), "builds resumed from a saved step")


if __name__ == "__main__":
    main()
