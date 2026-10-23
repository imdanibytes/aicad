"""R3 Task 6: solve the catalogue's traced extrusion outlines once, for `aicad.parts.frame_data.SOLVED`.

The kernel never solves a catalogue section at build time (R3 spec §2): each Misumi profile's It, C_w and shear centre
are data in the catalogue, with the mesh and the solver's version they were solved at. This script is how they were
made, and how they are remade when the outlines or the solver change (tests/kernel/test_r3_sections.py fails when
the data drift more than 0.5% from a fresh solve):

    uv run python tools/solve_extrusions.py

It prints the block to paste into frame_data.py: per profile its J (mm⁴), C_w (mm⁶), shear centre's offset from the
centroid (mm, its own axes) and the mesh's element count, with its polygon's area against the trace's."""
from aicad.kernel import warping
from aicad.parts.frame_data import OUTLINES


def main() -> None:
    print(f'SOLVED_WITH = "{warping.version().rsplit("|mesh", 1)[0]}|mesh A/{warping.CATALOGUE_MESH}"')
    print("SOLVED = {  # name: (J mm⁴, C_w mm⁶, shear centre off the centroid (x, y) mm, elements)")
    for name, o in OUTLINES.items():
        s = warping.solve_outline(o.outer, o.holes)
        sc = tuple(0.0 if abs(v) < 5e-4 else round(v, 3) for v in s.shear_centre)
        area = warping.outline_polygon(o.outer, o.holes).area
        print(f'    "{name}": ({s.j:.5g}, {s.cw:.5g}, {sc}, {s.mesh}),  # polygon A {area:.1f} (trace {o.area})')
    print("}")


if __name__ == "__main__":
    main()
