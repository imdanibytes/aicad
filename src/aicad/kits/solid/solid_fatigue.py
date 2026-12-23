"""Fatigue from the states a sim runs through: how much of a body's life-long strength its stress uses as it swings from
one state to another, node by node (`used`). One state alone says nothing of it: the same mesh must carry them all.

The swing between two states is a stress of its own; its half, as von Mises reads it, is the amplitude, held to the
material's endurance; what they have in common is the mean, held to its ultimate strength where it pulls (Goodman's
line). A mean that presses is given no credit."""
from itertools import combinations

import numpy as np

from aicad.cards._core import Source
from aicad.kits.solid.elements import von_mises

VDI_2230 = Source("VDI 2230 part 1", "the fatigue amplitude of a screw rolled before it is hardened, on its stress area: "
                  "0.85 (150 / d + 45) MPa, d in mm, from 2 x 10^6 cycles on", "standard",
                  note="from memory, unread")


def used(stresses: list, endurance: float, ultimate: float) -> np.ndarray:
    """The share of its endless strength each node uses, the worst pair of `stresses` (each (n, 6), MPa) taken: 1 is
    Goodman's line."""
    out = np.zeros(len(stresses[0]))
    for a, b in combinations(stresses, 2):
        mean = (a + b) / 2
        pulls = mean[:, :3].sum(axis=1) > 0
        out = np.maximum(out, von_mises((a - b) / 2) / endurance + von_mises(mean) * pulls / ultimate)
    return out


def screw_amplitude(d: float) -> float:
    """The amplitude (MPa on its stress area) a screw of diameter `d` (mm) bears endlessly (`VDI_2230`)."""
    return 0.85 * (150 / d + 45)


__all__ = ["VDI_2230", "screw_amplitude", "used"]
