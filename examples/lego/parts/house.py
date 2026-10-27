"""A LEGO house on a 32 x 32 baseplate: aicad's scale example of an assembly of hundreds of small bought parts.

Intake:
- Purpose: a test of aicad on assemblies of hundreds to a thousand parts (given: "make something out of Lego to test
  assemblies with 100s or 1000 parts"), with LEGO's real brick geometry and its stud and tube fits (given by the
  project's brief). Which model is assumed: a house, because it scales by its size alone and uses the commonest
  elements.
- What it is: one-stud walls of 1 x N bricks in running bond (the joints of each course half a brick from the
  course under it, the corners interlocking), a door and a row of windows a storey (6 courses), and a gable roof of 45° slopes stepping in a stud a
  course, its gable ends of bricks, capped by a ridge of plates. Everything stands on a 3811 baseplate.
- Sizes (assumed): the house is `width` x `depth` studs outside (x, y) and `courses` bricks tall to the eaves.
  The defaults, 24 x 12 x 8, make a cottage of about 270 elements. `-o width=240mm -o depth=240mm -o courses=...`
  (a stud is 8mm, a course 9.6mm) scales it: aicad's parameters are lengths.
- The elements' geometry is `aicad.parts.lego`'s: studs, tubes and pins at the commonly published sizes, 0.1mm of
  play each side. They are bought (process "none", ABS), each in its LEGO colour (red walls, a dark bluish grey
  roof, a green baseplate: assumed), which the renders draw and the BOM lists.

Options considered:
1. One house whose size is its parameters, every element placed by `Layout` on the stud grid, a pattern per element
   class (aicad instances a class's body: one 3010 is built, not 200). Chosen: it scales in steps, and the parts are
   as many as the size asks.
2. A street of the same house patterned as sub-assemblies: cheaper for aicad (whole houses instanced), but it tests
   the instancing more than the scale, so it is a scale step of its own (`street.py`), not the model.
3. A mosaic or a solid stack: more parts per stud of size, but a stack has no structure (no openings, no roof) and
   few element kinds.

What aicad checks: no element shares volume with another as placed (the `parts-overlap` lint reads every pair of
bodies: a stud in its tube touches it, which passes); `Layout`'s grid (no two elements in one cell) and its clutch
(every element is held to the baseplate through studs, so the model lifts by its baseplate in one piece). It does not
check the clutch force (aicad has no plastic contact), nor whether a stud really grips: the fit is nominal line
contact.

    uv run aicad build parts/house.py --root examples/lego"""
from aicad import Assembly, Length, check, mm
from aicad.parts.lego import (
    Baseplate32,
    Brick1x1,
    Brick1x2,
    Brick1x3,
    Brick1x4,
    Layout,
    Plate1x2,
    Plate2x2,
    Plate2x4,
    Slope1x2,
    Slope2x2,
    Slope4x2,
)

STUD, COURSE = 8.0, 9.6  # mm
STOREY = 6  # courses: a storey's height, each with its row of windows
WALL_BRICKS = {4: Brick1x4, 3: Brick1x3, 2: Brick1x2, 1: Brick1x1}  # by length in studs
SLOPES = {4: Slope4x2, 2: Slope2x2, 1: Slope1x2}  # by width in studs
RIDGE = {4: Plate2x4, 2: Plate2x2, 1: Plate1x2}  # by length along the ridge
# the colours (assumed: a red-brick cottage, its roof grey, on a green baseplate), LEGO's names (`LEGO_COLOURS`)
WALLS, ROOF, GROUND = "Red", "Dark Bluish Gray", "Green"


def _pieces(start: int, end: int, phase: int, sizes) -> list[tuple[int, int]]:
    """`(at, length)` covering cells start..end-1 with the largest of `sizes` that fit between the bond's joints
    (every 4 cells, `phase` cells on): the joints of one course fall half a brick from the course under it."""
    out, at = [], start
    while at < end:
        joint = at + 4 - (at + phase) % 4  # the next joint after `at`
        room = min(joint, end) - at
        size = max(s for s in sizes if s <= room)
        out.append((at, size))
        at += size
    return out


def _runs(cells: list[int]) -> list[tuple[int, int]]:
    """Consecutive runs `(start, end)` of sorted `cells`."""
    out = []
    for c in cells:
        if out and c == out[-1][1]:
            out[-1] = (out[-1][0], c + 1)
        else:
            out.append((c, c + 1))
    return out


def house(lay: Layout, x0: int, y0: int, w: int, d: int, courses: int) -> None:
    """A house `w` x `d` studs with its low corner at cell (x0, y0), its walls `courses` bricks tall, into `lay`."""
    door = (x0 + w // 2 - 2, 4, 0, 5)  # (from, cells, first course, courses): the front's door, 4 wide, 5 tall
    # a row of windows 2 wide and 3 courses tall on each storey of 6 courses, from course 2, while a course of wall
    # stays over them
    rows = [(s * STOREY + 2, 3) for s in range(courses) if s * STOREY + 2 + 3 < courses]
    windows_x = [x0 + w // 4 - 1, x0 + 3 * w // 4 - 1]  # two each on the front (beside the door) and the back
    windows_y = [y0 + d // 2 - 1]
    beside = [x for x in windows_x if not (door[0] - 2 < x < door[0] + 5)]
    openings = {"front": [door] + [(x, 2, c, k) for x in beside for c, k in rows],
                "back": [(x, 2, c, k) for x in windows_x for c, k in rows],
                "left": [(y, 2, c, k) for y in windows_y for c, k in rows],
                "right": [(y, 2, c, k) for y in windows_y for c, k in rows]}

    def open_at(side: str, cell: int, course: int) -> bool:
        return any(a <= cell < a + n and c0 <= course < c0 + k for a, n, c0, k in openings[side])

    for c in range(courses):
        level, phase = 3 * c, 2 * (c % 2)
        long_ = c % 2 == 0  # even courses: the front and back run the full width, the sides between them
        xs = range(x0, x0 + w) if long_ else range(x0 + 1, x0 + w - 1)
        ys = range(y0 + 1, y0 + d - 1) if long_ else range(y0, y0 + d)
        for side, y in (("front", y0), ("back", y0 + d - 1)):
            for a, b in _runs([x for x in xs if not open_at(side, x, c)]):
                for at, n in _pieces(a, b, phase - x0, WALL_BRICKS):
                    lay.add(WALL_BRICKS[n], at, y, level, turn=90, colour=WALLS)
        for side, x in (("left", x0), ("right", x0 + w - 1)):
            for a, b in _runs([y for y in ys if not open_at(side, y, c)]):
                for at, n in _pieces(a, b, phase - y0, WALL_BRICKS):
                    lay.add(WALL_BRICKS[n], x, at, level, colour=WALLS)
    # the roof: a row of slopes each side a course, stepping in a stud, the gable ends' bricks between them
    eaves = 3 * courses
    rows = (d - 2) // 2
    for r in range(rows):
        level, phase = eaves + 3 * r, 2 * (r % 2) - x0
        for at, n in _pieces(x0, x0 + w, phase, SLOPES):
            lay.add(SLOPES[n], at, y0 + r, level, colour=ROOF)  # falls toward -y
            lay.add(SLOPES[n], at, y0 + d - 2 - r, level, turn=180, colour=ROOF)  # falls toward +y
        lo, hi = y0 + r + 2, y0 + d - 2 - r
        for x in (x0, x0 + w - 1):
            for at, n in _pieces(lo, hi, 2 * (r % 2) - y0, WALL_BRICKS):
                lay.add(WALL_BRICKS[n], x, at, level, colour=WALLS)
    # the ridge: plates across the last two stud rows
    for at, n in _pieces(x0, x0 + w, 0, RIDGE):
        lay.add(RIDGE[n], at, y0 + rows, eaves + 3 * rows, turn=0 if n == 1 else 90, colour=ROOF)


class LegoHouse(Assembly):
    width: Length = 24 * STUD * mm  # outside, along x: 24 studs
    depth: Length = 12 * STUD * mm  # outside, along y: 12 studs (even: the roof's two sides meet at a ridge)
    courses: Length = 8 * COURSE * mm  # the walls' height: 8 bricks

    def build(self):
        w, d = round(self.width.value / STUD), round(self.depth.value / STUD)
        courses = round(self.courses.value / COURSE)
        lay = Layout(base=Baseplate32, base_colour=GROUND)
        house(lay, (32 - w) // 2, (32 - d) // 2, w, d, courses)
        lay.place(self)
        self._layout = lay

    def checks(self):
        lay = self._layout
        clashes, unheld = lay.clashes(), lay.unheld()
        yield check("every element on the stud grid, one to a cell", not clashes, measured=len(clashes),
                    expected=0) if not clashes else check(f"clashes: {'; '.join(clashes[:3])}", False)
        yield check("every element held to the baseplate through studs", not unheld, measured=len(unheld),
                    expected=0) if not unheld else check(f"unheld: {'; '.join(map(str, unheld[:3]))}", False)


__main_part__ = LegoHouse
