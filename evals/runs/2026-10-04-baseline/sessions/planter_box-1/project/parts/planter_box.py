"""A raised cedar planter on short legs, 900 x 400mm on the ground and 400mm deep (the walls),
for a patio. Four cedar corner posts stand inside the corners, run from the ground to the top
and are the legs below the walls; the walls are four courses of cedar boards, rebated at the
corners and screwed to the posts; the floor is cedar slats with drainage gaps, resting on two
ledgers housed in the posts, with a small cleat at each end.

Intake:
- purpose: a planter for soil and plants, on a patio, outdoors all year (given);
- size: about 900 x 400mm in plan, 400mm deep, on short legs so it is off the ground (given);
  the 400mm is the walls' height, their bottom edge to the top, and the legs add to it (assumed);
  the legs are 100mm, a hand's width: it airs the floor and lets water run off (assumed);
- material: cedar (given): western red cedar, 0.38g/cm3 (assumed), planed boards 28mm thick and
  100mm wide, posts 45 x 45mm, slats 20 x 85mm (assumed: the 28mm is what the bursting check
  needs at 800mm between the posts: a 20mm wall bows out and passes neither check);
- what it carries: soil, wet, 1600kg/m3 (assumed): about 175kg once watered. The slats and ledgers
  carry its weight to the four posts (the legs); it pushes the walls out, most at the bottom
  (the checks compute both). "Take the weight and not burst" (given);
- not rot (given): cedar is rot resistant; no glue and no paint (assumed: cedar weathers to
  grey, oil is optional); stainless steel screws (assumed: cedar's tannins eat plain steel
  ones); a slatted floor with 6 to 12mm gaps so water drains (assumed); legs that lift the floor
  off the patio (given: "on short legs"); the feet are end grain on the patio, which wicks
  water: plastic glides are optional (not modelled);
- plain or fancy: plain (assumed). The user is not a woodworker (given), so everything is a cut
  board and a screw: no mortises, no glue (assumed); the walls' corner is the one cut joint, a
  rebate, and the ledgers' housings are the only other;
- how made: a saw, a chisel, a drill and a screwdriver (assumed); process none (no printing);
- must it come apart: no (assumed; furniture), but every board is screwed, so a board can be
  replaced.

Options: (a) corner posts inside, boards rebated at the corners and screwed to the posts, the
floor on ledgers housed in the posts (chosen); (b) the same, with finger-jointed corners
(`options/planter_fingered.py`). A finger joint and a rebate are both plausible for a box of
solid wood, so both were modelled and compared (`aicad compare parts/planter_box.py
options/planter_fingered.py`): the same size, 900 x 400 x 500mm, the same mass, 15.81kg
(a finger joint and a rebate remove as much wood), the same 32 parts and 200 of 200 checks;
what differs is 16 kit calls (a rebate for a finger joint at each of 16 corners) and the end
boards, 372mm for the rebate against 400mm for the fingers. So the number does not choose: the
tools do. A finger joint is the stronger corner but needs a table saw and a finger jig; a
rebate takes a saw and a chisel, and here the corner posts and their screws hold the walls
against the soil's push, so the corner joint only has to locate the boards (chosen: rebate).
Set aside: butt corners nailed (end grain does not hold), a plywood floor (it rots outdoors and
cedar was asked for), a solid floor (it does not drain), a box with no posts and four legs
screwed under it (the posts are the legs and the walls' backing: fewer pieces).

Bill of materials (bought in; the holes are modelled, the screws are not):
- 68 x 5 x 60mm stainless steel (A2) wood screws (`WOOD5`): the boards to the posts, 2 per board
  per post (64), and 2 into each end cleat from the lowest end board (4);
- 16 x 4 x 45mm stainless steel (A2) wood screws (`WOOD4`): one at each end of each slat, into a
  ledger;
- 1 roll of landscape fabric (a permeable liner), stapled against the walls and the floor: it
  keeps the soil in and lets the water out;
- the soil, about 0.11 cubic metres (110 litres), is the load, not a part.
Pilot holes (3.5mm) are drilled in the posts, ledgers and cleats through the clearance holes
(5.5mm and 4.5mm) in the boards and slats, at assembly (not modelled).

Grain runs along every board; the slats run across the width. Cedar's swelling across the grain
(about 2% of a board's width) is taken by the gaps between the slats and by the 2mm the slats
stop short of the walls; no glue holds the floor (not modelled).

Where the design departs from a skill's convention, and why:
- `making-joints` bottom-groove: the floor is not in grooves in the four walls: it carries 175kg
  of wet soil and must drain, so it is slats on ledgers housed in the posts (a fixed shelf in
  dados, `shelf-housed`), and a 28mm wall grooved a third deep would be weakened where the soil
  pushes hardest.
- `making-joints` corner-joint: every corner is a `wood.rebate`; the inside corner posts, which the
  skill does not name, take the walls' screws and carry the soil's push.
- The skill lists a wood by name (ten woods; cedar is not one): it is listed here through the
  wood kit calls.
"""
from itertools import combinations

from aicad import Assembly, Bolt, Box, Holes, Length, Part, check, clearance, deg, gap, mm, no_interference
from aicad.kits import wood

# --- the screws: stainless steel wood screws, not in the catalog (the holes are what is modelled)
WOOD5 = Bolt(name="WOOD5", d=5 * mm, head_d=10 * mm, head_h=4 * mm, nut_af=8 * mm, nut_h=4 * mm,
             clearances={"close": 5.2 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm})  # 5 x 60mm, A2
WOOD4 = Bolt(name="WOOD4", d=4 * mm, head_d=8 * mm, head_h=3.5 * mm, nut_af=7 * mm, nut_h=3 * mm,
             clearances={"close": 4.2 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})  # 4 x 45mm, A2
SCREW5_LENGTH = 60 * mm
SCREW4_LENGTH = 45 * mm

# --- rules of thumb for cedar, outdoors and wet (typical, not a standard)
SOIL_DENSITY = 1600.0  # kg/m3, wet garden soil (assumed)
G = 9.81  # m/s2
CEDAR_MOR = 36.0  # MPa, western red cedar's modulus of rupture, green (Wood Handbook, typical)
SAFETY = 5.0  # a lasting wet load: a fifth of the break stress (typical)
ALLOWED = CEDAR_MOR / SAFETY  # 7.2MPa
CEDAR_E = 7200.0  # MPa, western red cedar's stiffness, green (Wood Handbook, typical)
CRUSH = 6.0  # MPa, a fifth of cedar's compression along the grain, about 31MPa green (typical)


def soil_pressure(depth: float) -> float:
    """The soil's push on a wall at a depth of soil (mm), N/mm2, taken as a fluid (wet soil, worst case)."""
    return SOIL_DENSITY * 1e-9 * G * depth  # kg/m3 to kg/mm3 (1e-9), then x g (m/s2) x depth (mm) gives N/mm2 (1e3 mm/m x 1e-3 N/(kg mm/s2))


class Cedar(Part):
    """Every piece of the planter: furniture, no process; cedar."""

    process = "none"
    material = "cedar"


class Post(Cedar):
    """A corner post, 45 x 45mm: the leg below the walls, the screws' backing above."""

    section: Length = 45 * mm
    height: Length = 500 * mm

    def build(self):
        self.stock = Box(self.section, self.section, self.height)
        self.port("foot", self.stock.bottom, load="up")  # the patio holds the post up


class Board(Cedar):
    """A wall board, its length along x, its thickness along y (inner face +y), standing on z = 0."""

    length: Length = 900 * mm
    thickness: Length = 28 * mm
    height: Length = 100 * mm
    post_u: Length = 399.5 * mm  # the posts' centres from the middle, along the board
    cleat_screw = False  # the lowest end boards also take two screws into the end cleat

    def build(self):
        self.board = Box(self.length, self.thickness, self.height)
        at = [(s * self.post_u, v) for s in (-1, 1) for v in (-25 * mm, 25 * mm)]
        if self.cleat_screw:  # two screws a hand's width in from the middle, near the bottom, into the cleat
            at += [(-60 * mm, -40 * mm), (60 * mm, -40 * mm)]
        self.screws = Holes(clearance(WOOD5), at=at).through(self.board.front)
        self.port("soil", self.board.back, load="-y")  # the soil pushes the inner face out, the posts' screws hold it


class CleatedBoard(Board):
    """The lowest end board: it also takes two screws into the end cleat."""

    cleat_screw = True


class Ledger(Cedar):
    """The floor's bearer: along x, housed at each end in a post."""

    length: Length = 784 * mm
    width: Length = 45 * mm
    height: Length = 60 * mm

    def build(self):
        self.beam = Box(self.length, self.width, self.height)
        self.port("seat", self.beam.top, load="down")  # the slats press down on it
        self.port("bearing", self.beam.bottom, load="up")  # the housings' floors hold it up


class Cleat(Cedar):
    """The end cleat: fills the floor's gap between the end wall and the slats, screwed to the end board."""

    width: Length = 45 * mm  # along x
    length: Length = 254 * mm  # along y, between the posts
    height: Length = 45 * mm

    def build(self):
        self.beam = Box(self.width, self.length, self.height)


class Slat(Cedar):
    """A floor slat: its length along x as modelled, 20mm thick, a screw at each end into a ledger."""

    length: Length = 342 * mm
    width: Length = 85 * mm
    thickness: Length = 20 * mm
    end_u: Length = 149.5 * mm  # the ledgers' centres from the middle

    def build(self):
        self.board = Box(self.length, self.width, self.thickness)
        self.screws = Holes(clearance(WOOD4), at=[(-self.end_u, 0 * mm), (self.end_u, 0 * mm)]).through(self.board.top)
        self.port("bed", self.board.top, load="down")  # the soil rests on it
        self.port("seat", self.board.bottom)  # it rests on the ledgers: gap() reads it


class PlanterBox(Assembly):
    length: Length = 900 * mm  # outside, along x
    width: Length = 400 * mm  # outside, along y
    depth: Length = 400 * mm  # the walls' height: bottom edge to top
    leg: Length = 100 * mm  # the ground to the walls' bottom edge
    t: Length = 28 * mm  # the walls' boards
    course: Length = 100 * mm  # a board's height: four courses make the depth
    post: Length = 45 * mm
    corner = "rebate"  # the walls' corner joint: "rebate" (chosen) or "finger" (the option, options/planter_fingered.py)
    slats: int = 8
    slat_w: Length = 85 * mm
    slat_t: Length = 20 * mm
    ledger_h: Length = 60 * mm
    cleat_h: Length = 45 * mm

    # ---- the numbers the build and the checks share
    def courses(self) -> int:
        return round(self.depth / self.course)

    def post_x(self) -> Length:
        return self.length / 2 - self.t - self.post / 2

    def post_y(self) -> Length:
        return self.width / 2 - self.t - self.post / 2

    def inside_length(self) -> Length:
        return self.length - 2 * self.t

    def inside_width(self) -> Length:
        return self.width - 2 * self.t

    def slat_gap(self) -> Length:
        clear = self.inside_length() - 2 * self.post  # between the posts' inner faces
        return (clear - self.slats * self.slat_w) / (self.slats + 1)

    def soil_depth(self) -> Length:
        return self.depth - self.slat_t

    def build(self):
        L, W, T, S = self.length, self.width, self.t, self.post
        rebate = wood.rebate_depth(T)  # 14mm: how far an end board reaches into a long one
        dado = wood.dado_depth(S)  # 15mm: how far a ledger reaches into a post
        px, py = self.post_x(), self.post_y()
        top = self.leg + self.depth

        # the four posts: legs below, backing for the screws above
        self.posts = {}
        for name, sx, sy in (("fl", -1, -1), ("fr", 1, -1), ("bl", -1, 1), ("br", 1, 1)):
            self.posts[name] = self.add(f"post_{name}", Post(section=S, height=top).at(sx * px, sy * py, 0 * mm))

        # the walls: long boards run the full length, end boards between them, rebated in
        end_len = W if self.corner == "finger" else W - 2 * (T - rebate)  # a finger joint's boards both run full size
        long_boards, end_boards = {"f": [], "b": []}, {"l": [], "r": []}
        for i in range(self.courses()):
            z = self.leg + i * self.course
            fix = dict(post_u=px)
            long_kw = dict(length=L, thickness=T, height=self.course, **fix)
            end_kw = dict(length=end_len, thickness=T, height=self.course, post_u=py)
            end_board = CleatedBoard if i == 0 else Board
            long_boards["f"].append(self.add(f"front_{i}", Board(**long_kw).at(0 * mm, -W / 2 + T / 2, z)))
            long_boards["b"].append(self.add(f"back_{i}", Board(**long_kw).at(0 * mm, W / 2 - T / 2, z, turn=180 * deg)))
            end_boards["l"].append(self.add(f"left_{i}", end_board(**end_kw).at(-L / 2 + T / 2, 0 * mm, z, turn=-90 * deg)))
            end_boards["r"].append(self.add(f"right_{i}", end_board(**end_kw).at(L / 2 - T / 2, 0 * mm, z, turn=90 * deg)))
        self.long_boards, self.end_boards = long_boards, end_boards

        # the floor: two ledgers housed in the posts, slats across them, a cleat at each end
        ledger_len = self.inside_length() - 2 * S + 2 * dado
        ledger_z = self.leg - self.ledger_h
        self.ledger_f = Ledger(length=ledger_len, width=S, height=self.ledger_h).at(0 * mm, -py, ledger_z)
        self.ledger_b = Ledger(length=ledger_len, width=S, height=self.ledger_h).at(0 * mm, py, ledger_z)
        self.cleat_l = Cleat(width=S, length=2 * py - S, height=self.cleat_h).at(-px, 0 * mm, self.leg + self.slat_t - self.cleat_h)
        self.cleat_r = Cleat(width=S, length=2 * py - S, height=self.cleat_h).at(px, 0 * mm, self.leg + self.slat_t - self.cleat_h)
        pitch = self.slat_w + self.slat_gap()
        x0 = -(self.inside_length() / 2 - S) + self.slat_gap() + self.slat_w / 2
        self.floor = []
        for i in range(self.slats):
            slat = Slat(length=self.inside_width() - 2 * mm, width=self.slat_w, thickness=self.slat_t, end_u=py)
            self.floor.append(self.add(f"slat_{i}", slat.at(x0 + i * pitch, 0 * mm, self.leg, turn=90 * deg)))

        # the joints, named: a rebate at every corner of every course, a dado for each ledger end
        why_rebate = "a rebated corner: an end board's end sits half way into the long board, glued-free and screwed to the post"
        for i in range(self.courses()):
            for fb, lr in ((f, l) for f in "fb" for l in "lr"):
                if self.corner == "finger":
                    joint = wood.finger_joint(long_boards[fb][i], end_boards[lr][i], reason="the option: a finger joint, the strongest easy box corner")
                else:
                    joint = wood.rebate(long_boards[fb][i], end_boards[lr][i], reason=why_rebate)
                setattr(self, f"rb_{fb}{lr}{i}", joint)
        why_dado = "the ledger carries the floor and the soil: housed in the post, so the post carries it, not the screws"
        for post, ledger in (("fl", self.ledger_f), ("fr", self.ledger_f), ("bl", self.ledger_b), ("br", self.ledger_b)):
            setattr(self, f"dado_{post}", wood.dado(self.posts[post], ledger, reason=why_dado))

    def checks(self):
        L, W, T, S = self.length, self.width, self.t, self.post
        wall = [b for course in (*self.long_boards.values(), *self.end_boards.values()) for b in course]
        posts = list(self.posts.values())
        floor = [self.ledger_f, self.ledger_b, self.cleat_l, self.cleat_r, *self.floor]
        # nothing overlaps: each post against every other piece, each corner's two boards, the floor against the walls
        for post in posts:
            for other in (*wall, *floor):
                yield no_interference(post, other)
        for fb in self.long_boards.values():
            for lr in self.end_boards.values():
                for a, b in zip(fb, lr):
                    yield no_interference(a, b)
        for slat in self.floor:
            for other in (self.ledger_f, self.ledger_b, self.cleat_l, self.cleat_r):
                yield no_interference(slat, other)
            for ledger in (self.ledger_f, self.ledger_b):
                yield gap(slat.seat, ledger.seat, at_most=0.1 * mm)  # the slat sits on the ledger
        for cleat, ends in ((self.cleat_l, self.end_boards["l"]), (self.cleat_r, self.end_boards["r"])):
            for board in ends:
                yield no_interference(cleat, board)

        # -- numbers (mm, N, MPa)
        t, h = T / mm, self.course / mm
        soil = self.soil_depth() / mm
        p = soil_pressure(soil)  # the bottom board's greatest push, N/mm2
        span = 2 * self.post_x() / mm  # between the screws at the posts' centres
        w = p * h  # N/mm along the lowest long board
        z_board = h * t**2 / 6
        i_board = h * t**3 / 12
        stress = w * span**2 / 8 / z_board
        bow = 5 * w * span**4 / (384 * CEDAR_E * i_board)
        yield check(f"the lowest long board's bending under the soil's push is within a fifth of cedar's 36MPa break stress (7.2MPa, typical)",
                    stress <= ALLOWED)
        yield check("the long boards bow out no more than 1/250 of the span under wet soil (typical)", bow <= span / 250)
        span_e = 2 * self.post_y() / mm
        yield check("the lowest end board's bending is within 7.2MPa (typical)",
                    p * h * span_e**2 / 8 / z_board <= ALLOWED)

        inside = (self.inside_length() / mm) * (self.inside_width() / mm) * soil  # mm3 of soil
        weight = inside * SOIL_DENSITY * 1e-9 * G  # N
        ledger_load = weight / 2
        ledger_span = (self.inside_length() - 2 * S) / mm
        wl = ledger_load / ledger_span
        z_led, i_led = (S / mm) * (self.ledger_h / mm) ** 2 / 6, (S / mm) * (self.ledger_h / mm) ** 3 / 12
        yield check("each ledger's bending under half the wet soil is within 7.2MPa (typical)",
                    wl * ledger_span**2 / 8 / z_led <= ALLOWED)
        yield check("each ledger sags no more than 1/250 of its span under wet soil (typical)",
                    5 * wl * ledger_span**4 / (384 * CEDAR_E * i_led) <= ledger_span / 250)
        slat_span = (2 * self.post_y() - S) / mm  # ledger centre to ledger centre
        ws = p * (self.slat_w / mm)
        z_slat = (self.slat_w / mm) * (self.slat_t / mm) ** 2 / 6
        yield check("a slat's bending between the ledgers under wet soil is within 7.2MPa (typical)",
                    ws * slat_span**2 / 8 / z_slat <= ALLOWED)
        per_post = weight / 4
        yield check("a post's compression under the wet soil, at the ledger's housing (a third of the post cut away), is within 6MPa",
                    per_post / ((S / mm) * (S / mm - wood.dado_depth(S) / mm)) <= CRUSH)
        yield check("the housings are a third of the post, at most half (typical)", wood.dado_depth(S) <= S / 2)
        yield check("the posts run 10mm or more below the ledgers' housings, a skirt (typical, making-joints)",
                    self.leg - self.ledger_h >= 10 * mm)

        bite5 = SCREW5_LENGTH - T
        yield check("a 60mm screw through a 28mm board bites 25mm or more into the post (typical)", bite5 >= 25 * mm)
        yield check("the 60mm screw does not come out of the post's far side (the post is 45mm: a board's 28 + 32)",
                    bite5 < S)
        yield check("a 45mm screw through a 20mm slat bites 25mm or more into the ledger (typical)",
                    SCREW4_LENGTH - self.slat_t >= 25 * mm)
        gaps = self.slat_gap()
        yield check("the slat gaps are 6 to 12mm: water drains, soil stays on the liner (typical)",
                    6 * mm <= gaps <= 12 * mm)
        clear = self.inside_length() - 2 * S  # the floor's length between the posts
        yield check("the gaps are 5% or more of the slatted floor's length (drainage, typical)",
                    (clear - self.slats * self.slat_w) / clear >= 0.05)
        yield check("the legs lift the walls 75mm or more off the patio (off the ground, assumed)", self.leg >= 75 * mm)
        yield check("the walls are 400mm deep: courses x board height (given)", self.courses() * self.course == self.depth)
        yield check("the planter is 900 x 400mm on the ground (given)",
                    abs(self.length - 900 * mm) < 1 * mm and abs(self.width - 400 * mm) < 1 * mm)


__main_part__ = PlanterBox
