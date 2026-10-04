"""A raised cedar planter on short legs: 900 x 400mm and 400mm deep outside, for soil.

Intake (each line marked given or assumed):
- purpose: a raised planter for a patio, filled with soil and plants (given);
- size: "about 900 by 400mm and 400mm deep" (given), read as the box's
  outside size, 900 long x 400 wide x 400 high, the legs coming under it, so
  500mm to the ground (assumed); the soil is then 337mm deep over the floor
  (measured below);
- material: cedar (given); western red cedar, air dry, 0.35 g/cm3 (assumed),
  untreated and unpainted: cedar resists rot by itself (assumed);
- legs: short, so the box is off the ground (given); 100mm (assumed);
- what it carries: wet soil, 1.8 t/m3 (assumed), 180kg when full; the
  checks compute it from the model's size (assumed load, from the user's
  "I'll fill it with soil");
- it must take the weight, not rot, not burst (given): the floor is slats
  on two cleats; the walls are held at the corners by posts; water drains
  through gaps between the floor slats; cedar and stainless steel only touch
  the soil, and only the feet touch the ground (the structure is assumed);
- plain or fancy: plain (assumed); the user is not a woodworker (given), so
  every board is a straight square cut and every fixing a screw: no jig, no
  chisel, no glue-up;
- tools: a saw, a drill and a screwdriver (assumed);
- fixings: stainless steel wood screws (assumed); a screw is not in
  aicad's catalog, so it is a custom `Bolt` and its holes are modelled.

Options considered:
- A, posts and slats (chosen): four 45mm posts at the corners, ground to top,
  so they are the legs too; four 25 x 100mm slats per wall screwed to the
  posts' faces; the floor is slats on two cleats screwed to the long walls.
  Every screw goes through the face of one board into the side grain of
  another, never into an end. A beginner makes square cuts and drills;
  the legs need no joint of their own; the soil's pressure on a long wall is
  carried to the posts by the slats' bending (checked below).
- B, a finger-jointed box (`options/planter_boxed.py`, built and compared):
  four 400mm-tall walls finger-jointed at the corners, a 12mm floor in
  grooves, four leg blocks under it. `aicad compare parts/planter_box.py
  options/planter_boxed.py`: A is 30 parts, 13.1kg, 87 checks pass; B is 9
  parts, 10.3kg, 10 checks pass. B has fewer parts only because each wall
  is modelled as one 400mm board: a real wall is a glued-up panel of three
  boards (cedar moves across its width, and a wide glued panel under a soil
  load can split), and its finger joints are cut with a jig and a table
  saw. B's floor sits in grooves with no drainage gaps (it would need
  drilled holes) and the legs are four more parts screwed under it. A is
  the better fit for a user who is not a woodworker, drains by design and
  its legs are structural; B's corners are stronger glued joints, but its
  joints and glue-ups are not for a beginner.
- C, a plain butt box screwed through the walls' ends (not modelled): screws
  into end grain pull out under the soil's pressure; a beginner's shortcut,
  not a design.

Chosen: A.

Construction (every board its own Part; x along the 900, y along the 400,
z up from the ground; the walls run from z = 100, the legs' height, to 500):
- 4 posts, 45 x 45 x 500, inside each corner against the walls' inside
  faces; the lower 100mm is the leg;
- 8 slats 900 x 100 x 25 (the front and back walls, four each) screwed to
  the posts' long-wall faces, two screws per slat end, 4mm clearance holes
  in the slat, 2.5mm pilot holes in the post;
- 8 slats 350 x 100 x 25 (the end walls) screwed to the posts' end-wall
  faces the same way, their ends touching the long slats' inside faces:
  a `wood.butt`, said to be held by the post, not by itself;
- 2 cleats 758 x 30 x 38, inside the long walls at the walls' bottom edge,
  seven screws each through the lowest long slat into the cleat;
- 8 floor slats 100 x 348 x 25, across the planter, resting on the cleats
  and screwed to each (a screw at each end), 6mm gaps between them for
  drainage; the two outer slats are notched round the posts.
Where the load goes: the soil's weight is on the floor slats, which rest
on the cleats, which hang from the long walls' lowest slats by the screws'
shear (seven screws a cleat); the posts' feet stand on the ground. The
soil's sideways pressure on a wall bows its slats between the posts and
pulls its screws out of the posts' side grain (both checked).

Grain, finish and the liner (not modelled): the grain runs along every
slat and post; no finish (never paint cedar that holds soil); a
breathable landscape-fabric liner is stapled to the walls' inside faces
and over the floor so soil stays in and water drains out (a plastic liner
would hold water against the wood: do not use one); the posts' feet are
end grain on the ground: stand them on pavers or plastic pads. The long
walls' slats are 25mm, thicker than the common 19mm, so they bow less
(checked).

Bill of materials (bought in; screws modelled as their holes):
- cedar: 4 posts 45 x 45 x 500; 8 slats 25 x 100 x 900; 8 slats 25 x 100 x
  350; 2 cleats 30 x 38 x 758; 8 floor slats 25 x 100 x 348;
- 94 x 4 x 50mm stainless steel (A2 or better) wood screws: 32 into posts
  from the long walls, 32 from the end walls, 14 through the long walls into
  the cleats, 16 through the floor slats into the cleats;
- 1 x landscape-fabric liner, about 1.5 m2, and staples;
- 4 x plastic feet or pavers under the legs (optional).

    aicad build parts/planter_box.py"""
from itertools import product

from aicad import Assembly, Bolt, Box, Extrude, Holes, Length, Part, Pose, Sketch, check, clearance, deg, gap, mm, no_interference
from aicad.kits import wood

# A #8 stainless wood screw, 4 x 50mm: 4mm thread and 8mm head. aicad's catalog has no wood screw, so it is
# a Bolt of its own: clearance() gives the first board's hole, and the pilot in the second is
# its own number (typical).
SCREW = Bolt(name="WOOD_4x50", d=4 * mm, head_d=8 * mm, head_h=3 * mm, nut_af=0 * mm, nut_h=0 * mm,
             clearances={"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})
SCREW_LEN = 50 * mm
PILOT = 0.625 * SCREW.d  # a pilot in softwood: about 60% of the thread's diameter, 2.5mm (typical)

SLAT_T = 25 * mm  # every slat's thickness (5/4 stock, typical)
SLAT_W = 100 * mm  # every slat's width: four make the 400mm wall
POST = 45 * mm
CLEAT_H = 38 * mm
CLEAT_W = 30 * mm
BITE = SCREW_LEN - SLAT_T  # how far a screw reaches into the second board: 25mm
PILOT_DEPTH = BITE + 2 * mm
CLEAT_SCREWS = (-3, -2, -1, 0, 1, 2, 3)  # seven per cleat, 120mm apart
CLEAT_PITCH = 120 * mm
FLOOR_SLATS = 8
FLOOR_PITCH = 106 * mm  # 100mm slats and 6mm drainage gaps


class Post(Part):
    """A corner post, 45 x 45, from the ground to the top: its lower part is the leg. Modelled
    with its +x face against an end wall's slats and its +y face against a long wall's: pilot holes
    in both. A post cannot be turned into its mirror image, so `MirrorPost` has them the other way
    round, for the two corners turned the other hand."""

    height: Length = 500 * mm
    leg: Length = 100 * mm
    END_FACE = "right"  # the face against an end wall (+x)
    LONG_FACE = "back"  # the face against a long wall (+y)

    def build(self):
        self.stock = Box(POST, POST, self.height)
        # where each slat's two screws enter; the end walls' and the long walls' at different heights
        # so the two screws never cross inside the post
        ends, longs = [], []
        for i in range(int(round((self.height - self.leg) / SLAT_W))):  # slats up each wall
            centre = self.leg + (i + 0.5) * SLAT_W - self.height / 2  # the slat's middle, from the face's centre
            ends += [(0 * mm, centre - 35 * mm), (0 * mm, centre + 35 * mm)]
            longs += [(0 * mm, centre - 20 * mm), (0 * mm, centre + 20 * mm)]
        self.end_pilots = Holes(PILOT, PILOT_DEPTH, at=ends).through(getattr(self.stock, self.END_FACE))
        self.long_pilots = Holes(PILOT, PILOT_DEPTH, at=longs).through(getattr(self.stock, self.LONG_FACE))
        self.port("foot", self.stock.bottom, load="up")  # the ground holds the post up


class MirrorPost(Post):
    """The post for the corners where the end wall is on +y and the long wall on +x."""

    END_FACE = "back"
    LONG_FACE = "right"


class LongSlat(Part):
    """A front or back wall slat, 900 x 25 x 100, its outside face (front, -y) out, with the
    clearance holes for the screws into the posts at each end."""

    length: Length = 900 * mm
    post_x: Length = 402.5 * mm  # a post's centre from the slat's middle

    def build(self):
        self.board = Box(self.length, SLAT_T, SLAT_W)
        self.post_screws = Holes(clearance(SCREW), at=[(sx * self.post_x, dz) for sx in (-1, 1)
                                                       for dz in (-20 * mm, 20 * mm)]).through(self.board.front)


class LowLongSlat(LongSlat):
    """The lowest slat of a long wall: it also takes the cleat, seven screws through it, and its
    inside face is where the cleat sits."""

    def build(self):
        super().build()
        drop = SLAT_W / 2 - CLEAT_H / 2  # the cleat's middle is this far below the slat's
        self.cleat_screws = Holes(clearance(SCREW), at=[(i * CLEAT_PITCH, -drop) for i in CLEAT_SCREWS]
                                  ).through(self.board.front)
        self.port("inside", self.board.back, load="-y")  # the soil pushes this face outward; the cleat sits on it


class EndSlat(Part):
    """An end wall slat, 25 x 350 x 100, its outside face (right, +x) out, with the clearance
    holes for the screws into the posts."""

    width: Length = 350 * mm
    post_y: Length = 152.5 * mm

    def build(self):
        self.board = Box(SLAT_T, self.width, SLAT_W)
        self.post_screws = Holes(clearance(SCREW), at=[(sy * self.post_y, dz) for sy in (-1, 1)
                                                       for dz in (-35 * mm, 35 * mm)]).through(self.board.right)


class LowEndSlat(EndSlat):
    """The lowest slat of an end wall: its inside face is what the outer floor slat clears."""

    def build(self):
        super().build()
        self.port("inside", self.board.left, load="+x")  # the soil pushes this face outward


class Cleat(Part):
    """A floor cleat, 758 x 25 x 38, along the inside of a long wall at its bottom edge, its
    outside face (front) against the lowest long slat. Its top carries the floor slats' ends."""

    length: Length = 758 * mm
    pitch: Length = FLOOR_PITCH

    def build(self):
        self.timber = Box(self.length, CLEAT_W, CLEAT_H)
        at = [((i - (FLOOR_SLATS - 1) / 2) * self.pitch, 0 * mm) for i in range(FLOOR_SLATS)]
        self.floor_pilots = Holes(PILOT, PILOT_DEPTH, at=at).through(self.timber.top)
        self.wall_pilots = Holes(PILOT, PILOT_DEPTH, at=[(i * CLEAT_PITCH, 0 * mm) for i in CLEAT_SCREWS]
                                 ).through(self.timber.front)
        self.port("seat", self.timber.top, load="down")  # the floor slats' ends rest here
        self.port("wall", self.timber.front)  # its outside face, against the long wall's lowest slat


class FloorSlat(Part):
    """A floor slat, 100 x 348 x 25, its length across the planter, resting on both cleats and
    screwed to each. The two outer slats are notched round the corner posts."""

    length: Length = 348 * mm
    notch: Length = 0 * mm  # the corner posts' side: +1mm for +x, -1mm for -x (a sign only); 0, no notch
    post_y: Length = 152.5 * mm

    def build(self):
        self.board = Box(SLAT_W, self.length, SLAT_T)
        self.cleat_screws = Holes(clearance(SCREW), at=[(0 * mm, sy * (175 * mm - CLEAT_W / 2)) for sy in (-1, 1)]).through(self.board.top)
        if self.notch != 0 * mm:  # 42 x 46: the post's 45mm and 1mm of play, cut from each end at the outer edge
            for name, sy in (('notch_a', -1), ('notch_b', 1)):
                at = (self.notch / abs(self.notch) * (SLAT_W / 2 - 21 * mm), sy * (self.length / 2 - 23 * mm))
                self.add(name, Extrude(Sketch.rect(42 * mm, 46 * mm).on(self.board.top, offset=at),
                                                 SLAT_T, cut=True))
        self.port("soil", self.board.top, load="down")  # the soil rests on it
        self.port("underside", self.board.bottom, load="up")  # the cleats hold it up
        self.port("side_a", self.board.left)  # for the drainage gap
        self.port("side_b", self.board.right)


class PlanterBox(Assembly):
    width: Length = 900 * mm  # outside, along x
    depth: Length = 400 * mm  # outside, along y
    height: Length = 400 * mm  # the walls', from their bottom edge to their top
    leg: Length = 100 * mm  # the ground to the walls' bottom edge

    def build(self):
        w, d, h, leg = self.width, self.depth, self.height, self.leg
        px, py = w / 2 - SLAT_T - POST / 2, d / 2 - SLAT_T - POST / 2  # a post's centre
        rows = int(round(h / SLAT_W))
        # the post's +x face is against an end wall, its +y face against a long wall: turned 0 and 180deg
        # at the corners (+,+) and (-,-), and MirrorPost, its +y and +x the other way round, turned
        # 90 and -90deg at (-,+) and (+,-)
        self.posts = Post(height=h + leg, leg=leg).at_each([Pose(px, py, 0 * mm, turn=0 * deg),
                                                            Pose(-px, -py, 0 * mm, turn=180 * deg)])
        self.mirror_posts = MirrorPost(height=h + leg, leg=leg).at_each([Pose(-px, py, 0 * mm, turn=90 * deg),
                                                                         Pose(px, -py, 0 * mm, turn=-90 * deg)])
        for i in range(rows):
            z = leg + i * SLAT_W
            long, end = (LowLongSlat, LowEndSlat) if i == 0 else (LongSlat, EndSlat)  # the lowest slats carry ports
            self.add(f"front_{i}", long(post_x=px).at(0 * mm, -(d / 2 - SLAT_T / 2), z))
            self.add(f"back_{i}", long(post_x=px).at(0 * mm, d / 2 - SLAT_T / 2, z, turn=180 * deg))
            self.add(f"right_{i}", end(width=d - 2 * SLAT_T, post_y=py).at(w / 2 - SLAT_T / 2, 0 * mm, z))
            self.add(f"left_{i}", end(width=d - 2 * SLAT_T, post_y=py).at(-(w / 2 - SLAT_T / 2), 0 * mm, z, turn=180 * deg))
        for i in range(rows):  # each end slat's ends touch the long walls' inside faces
            for end, side in product(("right", "left"), ("front", "back")):
                setattr(self, f"corner_{end}_{side}_{i}", wood.butt(
                    getattr(self, f"{end}_{i}"), getattr(self, f"{side}_{i}"),
                    reason="the end slat's end meets the long slat's inside face; the corner post, screwed to "
                           "both slats' faces into long grain, holds the corner, not this joint"))
        cy = d / 2 - SLAT_T - CLEAT_W / 2  # a cleat's middle
        self.add("cleat_front", Cleat().at(0 * mm, -cy, leg))
        self.add("cleat_back", Cleat().at(0 * mm, cy, leg, turn=180 * deg))
        fz = leg + CLEAT_H  # the floor slats' underside
        for i in range(FLOOR_SLATS):
            x = (i - (FLOOR_SLATS - 1) / 2) * FLOOR_PITCH
            notch = -1 * mm if i == 0 else 1 * mm if i == FLOOR_SLATS - 1 else 0 * mm
            self.add(f"floor_{i}", FloorSlat(length=d - 2 * SLAT_T - 2 * mm, notch=notch, post_y=py).at(x, 0 * mm, fz))

    # The soil and the wood. Numbers are typical, labelled where they are used.
    SOIL_DENSITY = 1.8e-6  # kg/mm3: wet garden soil, 1.8 t/m3 (typical)
    SOIL_UNIT_WEIGHT = 18e-6  # N/mm3 (1.8 t/m3 x g)
    LATERAL = 0.5  # the soil's sideways pressure over its depth's pressure, K0 (typical, 0.4 to 0.6)
    E_CEDAR = 7700.0  # N/mm2: western red cedar's modulus (typical)
    BENDING = 7.0  # N/mm2: working stress in bending, cedar (typical)
    WITHDRAWAL = 4.3  # N per mm of thread: a #8 screw in cedar's side grain (NDS formula, G 0.33, typical)
    SHEAR = 300.0  # N: a 4 x 50mm screw in cedar, load across it, one slat on a cleat (typical)

    def soil_depth(self) -> float:
        """The soil's depth over the floor, mm: the walls' top less the floor slats' top."""
        return float((self.height - CLEAT_H - SLAT_T) / mm)

    def checks(self):
        d, px = self.depth, self.width / 2 - SLAT_T - POST / 2
        t, w_slat = float(SLAT_T / mm), float(SLAT_W / mm)
        i_slat = w_slat * t ** 3 / 12  # mm4
        depth = self.soil_depth()
        # every pair of boards that sits next to another
        for i in range(FLOOR_SLATS):
            floor = getattr(self, f"floor_{i}")
            yield no_interference(floor, self.cleat_front)
            yield no_interference(floor, self.cleat_back)
            for posts in (self.posts, self.mirror_posts):
                yield no_interference(floor, posts)
        for posts in (self.posts, self.mirror_posts):
            yield no_interference(self.cleat_front, posts)
            yield no_interference(self.cleat_back, posts)
            for name in ("front", "back", "right", "left"):
                for i in range(4):
                    yield no_interference(getattr(self, f"{name}_{i}"), posts)
        # drainage: gaps between the floor slats, measured
        for i in range(FLOOR_SLATS - 1):
            a, b = getattr(self, f"floor_{i}"), getattr(self, f"floor_{i + 1}")
            yield gap(a.side_b, b.side_a, at_least=5 * mm, at_most=8 * mm)
        # the cleat sits against the lowest slat of its wall
        yield gap(self.cleat_front.wall, self.front_0.inside, at_most=0.1 * mm)
        yield gap(self.cleat_back.wall, self.back_0.inside, at_most=0.1 * mm)
        # the outer floor slats clear the end walls: some play for the cedar to swell
        yield gap(self.floor_0.side_a, self.left_0.inside, at_least=2 * mm, at_most=8 * mm)
        yield gap(self.floor_7.side_b, self.right_0.inside, at_least=2 * mm, at_most=8 * mm)
        # the walls hold the soil: a long wall's lowest slat, loaded by the soil's pressure at the floor,
        # as a beam between the posts (simply supported, uniform load)
        wall_load = self.LATERAL * self.SOIL_UNIT_WEIGHT * depth * w_slat  # N/mm along the slat
        span = float(2 * px / mm)
        sag = 5 * wall_load * span ** 4 / (384 * self.E_CEDAR * i_slat)
        yield check(f"a long wall's lowest slat bows under the soil by less than span/200 (typical): {sag:.1f}mm of {span / 200:.1f}",
                    sag < span / 200)
        stress = wall_load * span ** 2 / 8 / (w_slat * t ** 2 / 6)
        yield check(f"the long wall's lowest slat's bending stress is under cedar's working stress, 7 N/mm2 (typical): {stress:.1f}",
                    stress < self.BENDING)
        # the soil pushes each slat out: each end's two screws are pulled out of the post's side grain
        pull = wall_load * span / 2 / 2  # N per screw
        hold = self.WITHDRAWAL * float(BITE / mm)
        yield check(f"a wall slat's screws hold against the soil pushing out (withdrawal in cedar, typical): {pull:.0f}N pulls, {hold:.0f}N holds",
                    pull < hold)
        # the floor: a slat between the cleats, then the cleats' screws
        cleat_span = float((d - 2 * SLAT_T - CLEAT_W) / mm)
        floor_load = self.SOIL_UNIT_WEIGHT * depth * w_slat  # N/mm along a floor slat
        sag = 5 * floor_load * cleat_span ** 4 / (384 * self.E_CEDAR * i_slat)
        yield check(f"a floor slat sags under the soil by less than span/200 (typical): {sag:.2f}mm of {cleat_span / 200:.1f}",
                    sag < cleat_span / 200)
        weight = self.SOIL_DENSITY * depth * float((self.width - 2 * SLAT_T) / mm) * float((d - 2 * SLAT_T) / mm)  # kg
        per_screw = weight * 9.81 / 2 / len(CLEAT_SCREWS)  # N: half of the soil on each cleat
        yield check(f"each cleat screw takes less than 300N of the soil's {weight:.0f}kg in shear (typical): {per_screw:.0f}N",
                    per_screw < self.SHEAR)
        # a screw bites into the second board, and stays inside it
        yield check("a post's screws bite at least 15mm into the post and stay inside it (SCREW 50mm less the slat's 25mm)",
                    15 * mm <= BITE < POST)
        yield check("a cleat's screws bite at least 15mm and stay inside it (the cleat is 30mm thick)", 15 * mm <= BITE < CLEAT_W)
        # off the ground
        yield check("the legs lift the walls at least 75mm off the ground (typical, so wet cedar dries)", self.leg >= 75 * mm)


__main_part__ = PlanterBox
