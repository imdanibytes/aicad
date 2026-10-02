"""A board cut by a block at one corner (10 x 10 x 20mm removed), and by a
plug, a Tool, at the other."""
from aicad import Assembly, Cut, Part, Tool, mm
from aicad import Box as Prism


class Board(Part):
    def build(self):
        self.base = Prism(100 * mm, 50 * mm, 20 * mm)


class Block(Part):
    def build(self):
        self.base = Prism(30 * mm, 30 * mm, 30 * mm)


class Plug(Tool):
    approach = "+x"

    def build(self):
        self.base = Prism(30 * mm, 30 * mm, 30 * mm)


class Box(Assembly):
    def build(self):
        self.side = Board()
        self.block = Block().at(55 * mm, 30 * mm, -5 * mm)
        self.plug = Plug().at(-55 * mm, 30 * mm, -5 * mm)
        self.c1 = Cut(self.side, by=self.block)
        self.c2 = Cut(self.side, by=self.plug)
