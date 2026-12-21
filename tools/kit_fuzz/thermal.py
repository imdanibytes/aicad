"""Steady-state energy balance in a vented or sealed two-part enclosure."""
from math import isclose
from random import Random

from aicad.analysis.entity_keys import EntityKey
from aicad.kits.thermal.thermal_network import (
    AIR_RHO_CP, SIGMA, ThermalAir, ThermalLink, ThermalNode, solve_network,
)


def main(seed=404, cases=64):
    rng = Random(seed)
    board = EntityKey("part", "box.board")
    shell = EntityKey("part", "box.shell")
    for i in range(cases):
        ambient = rng.uniform(-20, 45)
        watts = rng.uniform(0.1, 10)
        h = rng.uniform(3, 25)
        flow = 0.0 if i % 2 else rng.uniform(0.001, 0.02)
        eps = rng.uniform(0.1, 0.95)
        patch = rng.uniform(0.0001, 0.002)
        exposed = rng.uniform(0.02, 0.15)
        nodes = {
            k: ThermalNode(area + patch, area, (eps,) * 3, 10, 0.001)
            for k, area in [(board, 0.01), (shell, exposed)]
        }
        links = {(board, shell): ThermalLink(patch, (rng.uniform(100, 5000),) * 3)}
        air = ThermalAir("air", (board,), (shell,), flow, (rng.uniform(5, 50),) * 3)
        temps = solve_network(nodes, links, {board: watts}, ambient, h, airs=(air,))

        # Internal exchanges cancel. Only the vent and outer half of the shell shed heat.
        radiation = 4 * eps * SIGMA * (ambient + 273.15) ** 3
        released = (temps[shell] - ambient) * (h + radiation) * exposed / 2
        released += (temps["air"] - ambient) * AIR_RHO_CP * flow
        assert isclose(watts, released, abs_tol=1e-9), (seed, i, watts, released)
        assert min(temps.values()) >= ambient, (seed, i, ambient, temps)
        assert temps[board] == max(temps.values()), (seed, i, temps)


if __name__ == "__main__":
    main()
