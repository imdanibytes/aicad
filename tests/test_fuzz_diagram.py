"""W5 Task 6 fuzz (spec §5, criterion 3): over machines of a few axes (each a board's step cable on a driver, the
driver fed from one of the supplies and wired to a motor, some axes with a limit switch), the wiring diagram's
destination labels are the landings' cores, one for one; every box lies on the drawing area, no box over another, no
line through a box or on another line; and the bytes are the same twice."""
from hypothesis import given
from hypothesis import strategies as st

from aicad import Pin, Power
from aicad.drawing.svg import write_svg
from aicad.kits.wiring.wiring_drawing import diagram
from aicad.kits.wiring import Cable
from aicad.kits.wiring.landing import landings
from tests.drawing.test_wiring_diagram import expected, layout_faults
from tests.parts import w5_bed as bed


def machine(axes: list, supplies: int):
    def build(self):
        psus = [bed.supply(0, name=f"Supply{i}") for i in range(supplies)]
        for i, p in enumerate(psus):
            setattr(self, f"psu{i}", p)
        for i, (fed_by, motor, switch) in enumerate(axes):
            board = bed.board(100, name=f"Board{i}")
            drv = bed.driver(200)
            setattr(self, f"board{i}", board)
            setattr(self, f"drv{i}", drv)
            psu = psus[fed_by % supplies]
            setattr(self, f"board{i}_feed", Cable("CF9_4X05", ends=(psu.dc_out, board.dc_in)))
            setattr(self, f"drv{i}_feed", Cable("CF9_4X05", ends=(psu.dc_out, drv.dc_in)))
            setattr(self, f"step{i}", Cable("CF9_3X014", ends=(board.x_step, drv.control)))
            if motor:
                mot = bed.motor(400)
                setattr(self, f"mot{i}", mot)
                setattr(self, f"motor{i}_cable", Cable("CF9_4X05", ends=(drv.motor, mot.lead)))
            if switch:
                sw = bed.device("Switch", [("contacts", Power.signal("out", form="contact"),
                                            (Pin("C", "com", source=bed.FIX), Pin("NO", "no", source=bed.FIX),
                                             Pin("NC", "nc", source=bed.FIX)), False)], 300, wiring="nc")
                setattr(self, f"sw{i}", sw)
                setattr(self, f"limit{i}", Cable("CF9_3X014", ends=(sw.contacts, board.limit)))

    return bed._machine(build)


axes = st.lists(st.tuples(st.integers(0, 3), st.booleans(), st.booleans()), min_size=1, max_size=7)


@given(axes, st.integers(1, 3))
def test_the_diagram_is_the_landings_and_lays_out_clear(axes, supplies):
    m = machine(axes, supplies)
    found = landings(m)
    d = diagram(m, found)
    got = sorted((x.box, x.port, x.pin, x.cable, x.core, x.far) for x in d.dests)
    assert got == sorted(expected(found))
    assert layout_faults(d) == []
    assert [write_svg(s) for s in d.sheets] == [write_svg(s) for s in diagram(m, landings(m)).sheets]
