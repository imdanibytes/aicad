"""Helpers for the extrusion frame: which slot of a beam faces where, and T-nuts placed in a slot at a coordinate."""
from aicad import joint, mm
from aicad.parts import Extrusion, TNut

# (the beam's axis, the direction its slot opens) -> the slot's port name, as aicad inspect shows them
SLOT = {
    ("x", "+y"): "slot_x0", ("x", "-y"): "slot_nx0", ("x", "+z"): "slot_y0", ("x", "-z"): "slot_ny0",
    ("y", "+x"): "slot_x0", ("y", "-x"): "slot_nx0", ("y", "-z"): "slot_y0", ("y", "+z"): "slot_ny0",
    ("z", "+x"): "slot_x0", ("z", "-x"): "slot_nx0", ("z", "+y"): "slot_y0", ("z", "-y"): "slot_ny0",
}
AXIS = {"x": 0, "y": 1, "z": 2}


class Beams:
    """The beams of an assembly: add() places one, nut() puts a T-nut in one of its slots at a coordinate."""

    def __init__(self, asm):
        self.asm = asm
        self.info = {}
        self.nuts = {}
        self.tags = {}
        self.top_hw = []
        self.bot_hw = []

    def add(self, name, p0, axis, length, section="HFS5-2020"):
        """A beam from p0 (mm) along +axis ('x', 'y' or 'z') for length mm."""
        kw = {} if axis == "z" else {"axis": "+" + axis}
        part = Extrusion(section, length=length * mm).at(p0[0] * mm, p0[1] * mm, p0[2] * mm, **kw)
        setattr(self.asm, name, part)
        self.info[name] = (p0, axis, length)
        return part

    def slot(self, name, normal):
        return getattr(getattr(self.asm, name), SLOT[(self.info[name][1], normal)])

    def nut(self, name, normal, coord, nut="HNTT5-5", tag=""):
        """A T-nut in beam `name`'s slot that opens toward `normal`, at `coord` mm along the beam's axis (world)."""
        p0, axis, length = self.info[name]
        mid = p0[AXIS[axis]] + length / 2
        part = TNut(nut)
        key = f"nut_{name}_{normal.replace('+', 'p').replace('-', 'n')}_{tag}{len(self.nuts)}"
        setattr(self.asm, key, part)
        joint(self.slot(name, normal), part.slot, offset=(0 * mm, (coord - mid) * mm, 0 * mm))
        self.nuts[key] = part
        self.tags[key] = tag
        return part


# (the beam's axis, the direction its slot opens) -> the slot frame's (u, v) directions in the world
UV = {
    ("x", "+y"): ("+z", "+x"), ("x", "-y"): ("-z", "+x"), ("x", "+z"): ("-y", "+x"), ("x", "-z"): ("+y", "+x"),
    ("y", "+x"): ("-z", "+y"), ("y", "-x"): ("+z", "+y"), ("y", "-z"): ("-x", "+y"), ("y", "+z"): ("+x", "+y"),
    ("z", "+x"): ("+y", "+z"), ("z", "-x"): ("-y", "+z"), ("z", "+y"): ("-x", "+z"), ("z", "-y"): ("+x", "+z"),
}
VEC = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}


def neg(d):
    return ("-" if d[0] == "+" else "+") + d[1]


def bracket_turn(axis, normal, toward):
    """The joint turn (deg) that puts a bracket's second leg toward `toward` when its first sits on the slot facing
    `normal` of a beam along `axis`: 0 -> -v of the slot frame, 90 -> +u, 180 -> +v, 270 -> -u (aicad inspect)."""
    u, v = UV[(axis, normal)]
    return {neg(v): 0, u: 90, v: 180, neg(u): 270}[toward]


def _bracket(self, anchor, normal, p, toward, second, tag):
    """A HBLFSN5 corner bracket on beam `anchor`'s face that its slot (opening toward `normal`) is in, its cube centred at
    coordinate p along the anchor, its second leg against beam `second`, which lies toward `toward` of the cube. A T-nut
    in each beam's slot under its leg."""
    from aicad import deg
    from aicad.parts import Bracket

    p0, axis, length = self.info[anchor]
    na = self.nut(anchor, normal, p, tag=tag)
    br = Bracket("HBLFSN5")
    key = f"br_{anchor}_{second}_{tag}"
    setattr(self.asm, key, br)
    mid = p0[AXIS[axis]] + length / 2
    joint(self.slot(anchor, normal), br.face_b, offset=(0 * mm, (p - mid) * mm, 0 * mm),
          turn=bracket_turn(axis, normal, toward) * deg)
    c = list(p0)
    c[AXIS[axis]] = p
    for i, n in enumerate(VEC[normal]):
        c[i] += n * 20  # the cube's centre: beam half 10 + cube half 10
    p1, axis2, _ = self.info[second]
    nb = self.nut(second, neg(toward), c[AXIS[axis2]], tag=tag)
    self.brackets.append((br, na, nb))
    (self.top_hw if c[2] > 210 else self.bot_hw).extend([br, na, nb])
    return br


Beams.bracket = _bracket
Beams.brackets = None


def build_frame(asm, B, h, fx, fyf, fyb):
    """The 12-beam frame (four posts, a top and a bottom rectangle butting them) with a bracket under or over each
    beam end, plus the back mid post for the third Z unit."""
    B.brackets = []
    side_len = fyb - fyf - 20
    front_len = 2 * (fx - 10)
    for nm, sx in (("l", -fx), ("r", fx)):
        B.add(f"top_{nm}", (sx, fyf + 10, h - 10), "y", side_len)
        B.add(f"bot_{nm}", (sx, fyf + 10, 10), "y", side_len)
        B.add(f"post_f{nm}", (sx, fyf, 0), "z", h)
        B.add(f"post_b{nm}", (sx, fyb, 0), "z", h)
    B.add("top_f", (-fx + 10, fyf, h - 10), "x", front_len)
    B.add("top_b", (-fx + 10, fyb, h - 10), "x", front_len)
    B.add("bot_f", (-fx + 10, fyf, 10), "x", front_len)
    B.add("bot_b", (-fx + 10, fyb, 10), "x", front_len)
    B.add("post_bm", (0, fyb, 20), "z", h - 40)
    for fb, py in (("f", fyf), ("b", fyb)):
        for lr, px in (("l", -fx), ("r", fx)):
            post = f"post_{fb}{lr}"
            xn = "+x" if lr == "l" else "-x"  # the post's face toward the other post
            yn = "+y" if fb == "f" else "-y"  # the post's face toward the other end
            xin = px + (10 if lr == "l" else -10)  # the face's x
            yin = py + (10 if fb == "f" else -10)
            for z, tw, pos in ((h - 30, "+z", "top"), (30, "-z", "bot")):
                slot_n = "-z" if tw == "+z" else "+z"  # the beam's slot that faces the bracket
                B.bracket(post, xn, z, tw, f"{pos}_{fb}", f"{post}x{pos}")
                B.bracket(post, yn, z, tw, f"{pos}_{lr}", f"{post}y{pos}")
    # the back mid post: its ends bracketed to the back beams, one bracket either side of it
    for side in ("+x", "-x"):
        B.bracket("post_bm", side, h - 30, "+z", "top_b", f"bmt{side}")
        B.bracket("post_bm", side, 30, "-z", "bot_b", f"bmb{side}")
