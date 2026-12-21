"""Fuzz patch resonance and the regular vs displaced array solvers."""

from dataclasses import replace
from math import isclose, pi
from random import Random

import numpy as np

from aicad.kits.rf.array import Array, Taper, direction, wavelength
from aicad.kits.rf.patch import design, resonance_at


def main(seed=71417, cases=64):
    rng = Random(seed)
    for i in range(cases):
        freq = rng.uniform(0.9e9, 12e9)
        er = rng.uniform(2, 6)
        h = rng.uniform(0.1, 1.2)
        strain = rng.uniform(-0.005, 0.005)
        length, width = design(freq, er, h)
        # Uniform strain scales every dimension, so frequency scales inversely.
        actual = resonance_at(length, width, h, er, strain=strain)
        assert isclose(actual * (1 + strain), freq, rel_tol=1e-12), (
            seed, i, freq, er, h, strain, actual
        )

        pitch = wavelength(freq) / 2
        array = Array(
            freq, rng.randint(1, 9), rng.randint(1, 9), pitch, pitch * rng.uniform(0.7, 1.3),
            taper_x=Taper(rng.choice(("uniform", "chebyshev", "taylor"))),
            steer=(rng.uniform(0, 60), rng.uniform(0, 360)),
            bits=rng.choice((None, 2, 5)),
        )
        shift = tuple(rng.uniform(-pitch, pitch) for _ in range(3))
        moved = replace(array, shifts=(shift,) * array.n)
        rays = direction(np.linspace(0, pi / 2, 23), rng.uniform(0, 2 * pi))
        sample = freq * rng.uniform(0.85, 1.15)
        # Rigid translation adds one common phase to the entire array.
        phase = np.exp(2j * pi * (rays @ shift) / wavelength(sample))
        np.testing.assert_allclose(
            moved.factor(sample, rays), phase * array.factor(sample, rays),
            rtol=1e-11, atol=1e-11, equal_nan=False,
            err_msg=f"{seed=} case={i} {array=} {sample=} {shift=}",
        )


if __name__ == "__main__":
    main()
