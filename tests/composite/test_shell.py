"""The layered shell under a wound vessel's strength (`aicad.kits.composite.shell`): a thin metal tube by hand, and a
yielding metal bottle with a hoop band that stops on its cylinder against CalculiX (axisymmetric solids, CAX8R at 2mm,
large displacements, hardening metal and orthotropic band; its answers recorded here)."""
import math

import numpy as np
import pytest

from aicad.kits.composite.shell import LayeredShell, WallMetal, WallPly

E, NU = 69000.0, 0.33


def test_a_thin_tube_is_the_hand_formula():
    R, t, half = 50.0, 0.5, 100.0
    z = np.linspace(-half, half, 201)
    none = 0 * z[1:]
    s = LayeredShell(0 * z + R, z, 0 * z, [WallMetal(none - t / 2, none + t / 2, E, NU, 1e9, 0.0, 0.0)])
    s.load(1.0, 0.5)
    mid = s.moved.reshape(-1, 3)[100, 0]
    # its ends are held in radius and rotation, one of them free along the axis under the end load
    assert mid == pytest.approx((R - t / 2) * R / (E * t) * (1 - NU / 2), rel=0.01)


def _bottle(h=2.0):
    """A 65mm bottle, an elliptic end to a 30mm opening each side, 3.4mm of metal and 3mm of hoop plies that stop 4mm
    short of the cylinder's ends."""
    R, depth, half, polar, wall, band = 65.0, 45.0, 100.0, 30.0, 3.4, 3.0
    stop = half - 4
    along = np.unique(np.r_[np.arange(0, half, h), stop])
    turn = np.linspace(0, math.acos(polar / R), 4000)
    r, z = R * np.cos(turn), half + depth * np.sin(turn)
    s = np.r_[0, np.cumsum(np.hypot(np.diff(r), np.diff(z)))]
    turn = np.interp(np.linspace(0, s[-1], int(s[-1] / h) + 1), s, turn)
    r = np.r_[0 * along + R, R * np.cos(turn)]
    z = np.r_[along, half + depth * np.sin(turn)]
    g = np.r_[0 * along, np.arctan2(R * np.sin(turn), depth * np.cos(turn))]
    r, z, g = np.r_[r[:0:-1], r], np.r_[-z[:0:-1], z], np.r_[-g[:0:-1], g]
    mid = (z[1:] + z[:-1]) / 2
    none = 0 * mid
    t = np.where(abs(mid) < stop, band, 1e-5)
    return LayeredShell(r, z, g, [WallMetal(none - wall, none, E, NU, 354.0, 550.0, 0.0),
                                  WallPly(none, t, none + math.pi / 2, 56500.0, 11000.0, 4200.0, 0.3, 1e9, 0.0, 0.0)]), mid


def test_a_yielding_bottle_is_calculixs():
    s, z = _bottle()
    middle = len(z) // 2
    start = s.volumes()[0]
    seen = {}
    for p in (10.0, 34.0, 0.0):
        s.load(p, 1.0)
        u = s.moved.reshape(-1, 3)[:, 0]
        seen[p] = s.volumes()[0] - start, (u[middle] + u[middle + 1]) / 2, s.fibres(1)[middle]
    assert seen[10.0][:2] == pytest.approx((9717, 0.0840), rel=0.02)
    assert seen[34.0] == pytest.approx((40694, 0.3227, 282.2), rel=0.01)  # the metal has yielded
    assert seen[0.0][0] == pytest.approx(7464, rel=0.05)  # what it keeps
