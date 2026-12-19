"""The cnc kit's catalogue kinds (open core spec §4.7; `Kit(kinds=...)`): the kinds of its rows (a machine's frame, head, boards and drag chains), each
with a query that finds it (`aicad catalog` alone prints it) and how to declare one of your own (shown under any row
of it). Pure Python."""
from aicad.library.lookup_kinds import Kind

KINDS = (
    Kind('extrusion', '2020', ('your own: Extrusion(spec=dataclasses.replace(cnc.HFS5_2040, name="MY_2040", mass_per_m=900*g/m, '
                  'source="your profile\'s maker"), length=400*mm)  (and its slot=, slot_depth=, tap=, its section\'s '
                  'area=, ix=, iy=, j= from its maker\'s table)',)),
    Kind('t-nut', 't-nut', ('your own: TNut(spec=TNutSpec(name="MY_NUT", slot=6*mm, screw=M5, width=5.6*mm, length=10*mm, '
              'height=5.8*mm, source="your nut\'s maker"))  (slot= its slot\'s opening: it joints only into a profile '
              'with that slot)',)),
    Kind('bracket', 'corner bracket', ('your own: Bracket(spec=BracketSpec(name="MY_BRACKET", slot=6*mm, screw=M5, leg=20*mm, width=20*mm, '
                'thickness=4*mm, hole_d=5.5*mm, holes=1, allowable=1000*N, source="your bracket\'s maker"))',)),
    Kind('spindle', 'spindle', ('your own: Spindle(spec=dataclasses.replace(cnc.DC52_500W, name="MY_SPINDLE", mass=1600*g, '
                'source="your spindle\'s listing"), nose=45*mm)  (a ToolSpec(...): its clamp_d, body_l, nose_d, mass, '
                'power_in, power_out, rpm_min, rpm_max and collet, the name of the collet its nut takes)',)),
    Kind('collet', 'er11', ('your own: EndMill("C3D_201", collet=ColletSpec("MY_ER11", range_min=0.5*mm, range_max=7*mm, '
               'nut_d=19*mm, nut_l=11.3*mm, length=18*mm))  (its nut_d and nut_l are its head\'s nut, here the '
               'ER11\'s, which the VFD65_1500W takes: a cutter joints into a head whose collet has that nut; the '
               'DC52_500W\'s ERM11 mini nut is 16 x 12mm; system="router" for a trim router\'s own)',)),
    Kind('end_mill', 'end mill', ('your own: EndMill(spec=EndMillSpec(name="MY_6MM", shank=6*mm, d=6*mm, flute_l=22*mm, oal=50*mm, '
                 'flutes=2), collet="ER11")',)),
    Kind('board', 'board', ('your own: Board(spec=BoardSpec(name="my_board", length=60*mm, width=55*mm, thickness=1.6*mm, '
              'hole_d=3.2*mm, screw=M3, parts_h=14*mm, holes=((3.5*mm, 3.5*mm), ...), source="your board\'s drawing"))',)),
    Kind('drag_chain', 'drag chain', ('your own: cnc.DragChain(spec=cnc.ChainSpec(name="MY_CHAIN", inner_h=15*mm, '
                  'inner_w=20*mm, outer_h=19.3*mm, outer_w=28.2*mm, r=38*mm, bend_h=95*mm, clearance=110*mm, '
                  'pitch=20*mm, source="..."), stroke=300*mm)',
                  '  (r to its pitch line; k= the length\'s add-on for its bend (default π·R + 2·pitch); on the '
                  'slide: mech.Slide(..., chains=[self.chain]), the whole chain re-solved as it moves, its bend at '
                  'half the travel; tray= the part its lower run rests on)')),
)
