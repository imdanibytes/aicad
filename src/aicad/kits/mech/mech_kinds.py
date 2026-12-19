"""The mech kit's catalogue kinds (open core spec §4.7; `Kit(kinds=...)`): the kinds of its rows (motion parts), each
with a query that finds it (`aicad catalog` alone prints it) and how to declare one of your own (shown under any row
of it). Pure Python."""
from aicad.library.lookup_kinds import Kind

KINDS = (
    Kind('motor', 'nema17', ('your own: Nema(spec=dataclasses.replace(mech.nema(17), length=38*mm, source="your motor\'s drawing"))',)),
    Kind('coupler', '5x8', ('your own: Coupler(spec=CouplerSpec(name="MY_5X8", d1=5*mm, d2=8*mm, od=20*mm, length=26*mm, '
                'set_from_end=5*mm, source="the maker\'s drawing"))',)),
    Kind('lead_screw', 'tr8x2', ('your own: LeadScrew("Tr10x3", length=200*mm)  (any trapezoidal designation; "Tr8x8(P2)" for '
                   'four starts)',)),
    Kind('flange_nut', 't8', ('your own: FlangeNut(spec=FlangeNutSpec(name="MY_T8", thread_d=8*mm, flange_d=22*mm, '
                   'flange_t=3.5*mm, length=15*mm, body_d=10.2*mm, hole_d=3.5*mm, pcd=16*mm, source="..."))',)),
    Kind('rod', 'rod8', ('your own: Rod(spec=RodSpec(name="ROD6", d=6*mm, source="..."), length=150*mm)',)),
    Kind('linear_bearing', 'lm8uu', ('your own: LinearBearingSpec(name="LMK8UU", bore=8*mm, od=15*mm, length=24*mm, '
                       'groove_pitch=17.5*mm, groove_w=1.1*mm, groove_d=14.3*mm, source="the maker\'s drawing")',)),
    Kind('shaft_support', 'sk8', ('your own: ShaftSupport(spec=ShaftSupportSpec(name=..., shaft=..., axis_h=..., ...))',)),
    Kind('bearing_block', 'sc8uu', ('your own: BearingBlock(spec=BearingBlockSpec(name=..., shaft=..., axis_h=..., ...))',)),
    Kind('rail', 'mgn12', ('your own: Rail(spec=RailSpec(name=..., width=..., height=..., ...), length=...)',)),
    Kind('carriage', 'mgn12h', ('your own: Carriage(spec=CarriageSpec(name=..., rail=..., height=..., ...))',)),
    Kind('pillow_block', 'kfl08', ('your own: PillowBlock(spec=PillowBlockSpec(name=..., bore=..., length=..., ...))',)),
    Kind('pulley', 'gt2 pulley', ('your own: Pulley(spec=PulleySpec(name="GT2_24T_6", teeth=24, belt=6*mm, bore=8*mm, pd=15.28*mm, '
               'od=14.77*mm, face=7*mm, flange_d=19*mm, flange_t=1*mm, hub_d=18*mm, hub_l=7*mm, grub_z=3.5*mm, '
               'source="your pulley\'s drawing"))',)),
    Kind('idler', 'idler', ('your own: Idler(spec=IdlerSpec(name="MY_IDLER", teeth=20, belt=6*mm, bore=5*mm, od=12.22*mm, '
              'face=7*mm, flange_d=18*mm, flange_t=1*mm, source="..."))  (a stack of bearings: mech.IdlerStack([...]))',)),
    Kind('belt', 'gt2 belt', ("your own: mech.Belt([...], width=6*mm)  (GT2 6 and 9mm; another profile is not modelled)",)),
    Kind('servo', 'sg90', ('your own: Servo(spec=dataclasses.replace(mech.SG90, name="MY_SERVO", hole_pitch=28*mm, '
              'source="your servo\'s drawing"))',)),
    Kind('horn', 'servo horn', ('your own: ServoHorn(spec=dataclasses.replace(mech.horn("single"), arm=15*mm))',)),
    Kind('ball_screw', 'sfu1204', ('your own: BallScrew(spec=BallScrewSpec(name="MY1204", d=12*mm, lead=4*mm, ball=2.5*mm, '
                   'pitch_d=12.25*mm, root=9.7*mm, ca=5800*N, c0a=11100*N, ca_alt=5800*N, c0a_alt=11100*N, '
                   'nut_k=255000*N/mm, play=0.05*mm, lead_error=0.05*mm, shaft_mass=870*g/m, nut="SFU1204", '
                   'fixed="BK10", floating="BF10", source="your screw\'s drawing"), length=400*mm)',
                   '  (ends for units aicad does not list: fixed_end=FixedEnd(...), floating_end=FloatingEnd(...) '
                   'from its drawing, a FixedEnd as floating_end for fixed-fixed; fixed=None or floating=None a plain '
                   'thread to that tip; a catalog size with other ends: BallScrew("SFU1204", length=400*mm, '
                   'fixed="FK10", floating="FF10"))',)),
    Kind('ball_nut', 'ball nut', ('your own: BallNut(spec=BallNutSpec(name=..., screw_d=..., body_d=..., flange_d=..., hole_d=..., '
                 'screw=M4, ...))',)),
    Kind('end_support', 'bk12', ('your own: EndSupport(spec=EndSupportSpec(name="MY_BK", style="fixed", shape="block", bore=10*mm, '
                    'length=25*mm, width=60*mm, height=39*mm, hole_d=6.6*mm, cbore_d=10.8*mm, cbore_h=5*mm, '
                    'pitch=46*mm, mass=390*g, ca=6080*N, axial=3100*N, centre_h=22*mm, body_w=34*mm, ear_h=32.5*mm, '
                    'pitch_along=13*mm, screw=M6, source="your unit\'s drawing"))',
                    '  (a floating flange unit: EndSupport(spec=EndSupportSpec(name="MY_FF", style="supported", '
                    'shape="flange", bore=8*mm, length=12*mm, width=35*mm, height=43*mm, hole_d=3.4*mm, '
                    'cbore_d=6.5*mm, cbore_h=4*mm, pitch=35*mm, mass=70*g, ca=3350*N, c0=1400*N, flange_d=43*mm, '
                    'flange_t=7*mm, pilot=28*mm, screw=M3, source="your unit\'s drawing")); a block draws centre_h, '
                    'body_w, ear_h (pitch_along for four holes), a flange flange_d, flange_t, pilot)',)),
    Kind('dc_motor', 'bldc'),
)
