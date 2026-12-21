"""Probe the flat-field limits of mirrored cabinet cable entries."""

from random import Random

from aicad import mm
from aicad.kits import cabinet


def main(seed=2841, cases=80):
    rng = Random(seed)
    for i in range(cases):
        size = tuple(rng.randint(280, 600) * mm for _ in range(3))
        shell = cabinet.shell(size)
        lo, hi, bottom, top = shell.flat("right")
        # A brush plate needs room for its whole frame, including the lip.
        width, height, _ = cabinet.BRUSH_100.frame
        u = rng.uniform(lo + width / 2, hi - width / 2)
        v = rng.uniform(bottom + height / 2, top - height / 2)
        margin = rng.choice((-0.01, 0, 0.01))
        edge = i % 4
        if edge < 2:
            u = (lo + width / 2 + margin, hi - width / 2 - margin)[edge]
        else:
            v = (bottom + height / 2 + margin, top - height / 2 - margin)[edge - 2]

        # Opposite panel frames have reversed u, but the same world y and z.
        right = shell.at_point("right", (u, v))
        left = shell.at_point("left", (-u, v))
        ctx = (seed, i, size, u, v, margin)
        assert left == (-right[0], right[1], right[2]), ctx
        for panel, x in (("right", u), ("left", -u)):
            entry = cabinet.entry(panel, (x * mm, v * mm), cabinet.BRUSH_100, name="feed")
            try:
                cabinet.shell(size, openings=[entry])
            except cabinet.CabinetError as exc:
                assert margin < 0 and "flat field" in str(exc), (ctx, panel, exc)
            else:
                assert margin >= 0, (ctx, panel)


if __name__ == "__main__":
    main()
