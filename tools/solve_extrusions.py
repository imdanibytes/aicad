"""R3 Task 6: solve the catalogue's traced extrusion outlines once, for `aicad.kits.cnc.frame_data.SOLVED`.

The kernel never solves a catalogue section at build time (R3 spec §2): each Misumi profile's It, C_w and shear centre
are data in the catalogue, with the mesh and the solver's version they were solved at. This script is how they were
made, and how they are remade when the outlines or the solver change (tests/kernel/test_r3_sections.py fails when
the data drift more than 0.5% from a fresh solve):

    uv run python tools/solve_extrusions.py

It prints exactly the block to paste into frame_data.py (`SOLVED_WITH` and `SOLVED`): per profile its J (mm⁴), C_w
(mm⁶) and the mesh's element count. It refuses a profile whose shear centre is off its centroid by 5µm or more (the
catalogue takes each at its centroid: all six are symmetric about both axes)."""
from aicad.structure.kernel import warping
from aicad.kits.cnc.frame_data import OUTLINES


def main() -> None:
    print(f'SOLVED_WITH = "{warping.version().rsplit("|mesh", 1)[0]}|mesh A/{warping.CATALOGUE_MESH}"')
    print("SOLVED = {  # name: (J, C_w, elements)")
    for name, o in OUTLINES.items():
        s = warping.solve_outline(o.outer, o.holes)
        if max(abs(v) for v in s.shear_centre) >= 5e-3:
            raise SystemExit(f"{name}: its shear centre is {s.shear_centre}mm off its centroid: not symmetric")
        print(f'    "{name}": ({s.j:.5g}, {s.cw:.5g}, {s.mesh}),')
    print("}")


if __name__ == "__main__":
    main()
