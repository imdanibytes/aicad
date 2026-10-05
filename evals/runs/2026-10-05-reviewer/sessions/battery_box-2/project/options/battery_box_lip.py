"""Option b for the lid: a friction lip instead of snap tongues. The same box; the lid has two
lip strips inside the long walls, 0.3mm from them, that hold it by friction alone. Kept out of
parts/ so `aicad test` builds only the chosen design; compared with `aicad compare`."""
from aicad import Box, Chamfer, Length, check, gap, min_wall, mm, no_interference
from parts.battery_box import BatteryBox, Lid


class LipLid(Lid):
    lip_h: Length = 3 * mm
    lip_t: Length = 1.5 * mm
    lip_gap: Length = 0.3 * mm
    lip_l: Length = 20 * mm

    def build(self):
        t = self.thickness
        self.plate = Box(self.width, self.depth, t)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.bottom)
        self.port("seat", self.plate.top)
        self.rib = Box(self.rib_t, self.inner_w - 0.6 * mm, self.rib_h).on(self.plate.top)
        self.port("rib_face", self.rib.top)
        y = self.inner_w / 2 - self.lip_gap - self.lip_t / 2
        for sx, tx in ((-1, "n"), (1, "p")):  # two strips a side, clear of the rib in the middle
            for sy, ty in ((-1, "n"), (1, "p")):
                self.add(f"lip_{tx}{ty}", Box(self.lip_l, self.lip_t, self.lip_h).at(sx * 14 * mm, sy * y, t))

    def checks(self):
        yield min_wall()


class BatteryBoxLip(BatteryBox):
    lid_class = LipLid

    def lid_checks(self):
        yield no_interference(self.lid, self.case)


__main_part__ = BatteryBoxLip
