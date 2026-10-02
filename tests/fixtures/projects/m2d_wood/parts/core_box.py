"""The kit box with the kit's calls written out in core spelling, as
`aicad inspect parts/kit_box.py:KitBox` prints them: a `meeting` per joint
and the `Cut`s it makes. It must build to the same geometry as
kit_box.py (spec M2d Task 2)."""
from itertools import combinations

from aicad import Assembly, Cut, deg, meeting, mm, no_interference

from parts.kit_box import BOTTOM_UP, LENGTH, T, WIDTH, Bottom, Wall


class CoreBox(Assembly):
    def build(self):
        self.front = Wall().at(0 * mm, -WIDTH / 2 + T / 2, 0 * mm)
        self.back = Wall().at(0 * mm, WIDTH / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = Wall(length=WIDTH).at(-LENGTH / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=WIDTH).at(LENGTH / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        self.bottom = Bottom().at(0 * mm, 0 * mm, BOTTOM_UP)
        self.fl_meeting = meeting(self.front, self.left)
        self.fl_front = Cut(self.front, by=self.fl_meeting.slabs(7, along="edge")[1::2])
        self.fl_left = Cut(self.left, by=self.fl_meeting.slabs(7, along="edge")[0::2])
        self.fr_meeting = meeting(self.front, self.right)
        self.fr_front = Cut(self.front, by=self.fr_meeting.slabs(7, along="edge")[1::2])
        self.fr_right = Cut(self.right, by=self.fr_meeting.slabs(7, along="edge")[0::2])
        self.bl_meeting = meeting(self.back, self.left)
        self.bl_back = Cut(self.back, by=self.bl_meeting.slabs(7, along="edge")[1::2])
        self.bl_left = Cut(self.left, by=self.bl_meeting.slabs(7, along="edge")[0::2])
        self.br_meeting = meeting(self.back, self.right)
        self.br_back = Cut(self.back, by=self.br_meeting.slabs(7, along="edge")[1::2])
        self.br_right = Cut(self.right, by=self.br_meeting.slabs(7, along="edge")[0::2])
        self.gf_meeting = meeting(self.front, self.bottom)
        self.gf_front = Cut(self.front, by=self.gf_meeting)
        self.gb_meeting = meeting(self.back, self.bottom)
        self.gb_back = Cut(self.back, by=self.gb_meeting)
        self.gl_meeting = meeting(self.left, self.bottom)
        self.gl_left = Cut(self.left, by=self.gl_meeting)
        self.gr_meeting = meeting(self.right, self.bottom)
        self.gr_right = Cut(self.right, by=self.gr_meeting)

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
