"""The wiring kit's catalogue kinds (`Kit(kinds=...)`): the kinds of its rows, each with a query that finds it (`aicad
catalog` alone prints it) and how to declare one of your own. Pure Python."""
from aicad.library.lookup_kinds import Kind

KINDS = (
    Kind("cable", "chainflex", (
        'your own: CableSpec(name="MY_CABLE", od=6*mm, cores=4, k_moving=7.5, k_fixed=4, mm2=0.5*mm2, '
        'source="its datasheet"), then Cable(spec, ends=(a, b))  (flex_rated=False with no k for a cable with '
        'no datasheet: 10 x d, aicad\'s choice, and cables_ok warns it is unrated)',)),
    Kind("terminal", "jst xh", (
        'your own: Terminal(name="MY_PLUG", allowance=12*mm, rating=4.0, pins=4, source="its datasheet")  '
        '(a port\'s hardware=: its allowance is the cable length it takes, rating amps per contact)',)),
    Kind("clip", "tie mount", (
        'your own: ClipSpec(name="MY_BASE", family="adhesive_base", footprint=(20*mm, 20*mm), height=4*mm, '
        'tie_max=4.8*mm, source="its datasheet"), then Clip(spec, on=self.<part>, face="+z", at=xyz(...), '
        'along="x")  (families: push, adhesive_base, screw_base, adhesive_clip, p_clip, edge, t_slot, tie_slot; '
        'aicad help clips)',)),
    Kind("tie", "cable tie", (
        'your own: TieSpec(name="MY_TIE", width=3.6*mm, thickness=1.2*mm, bundle=(1.5*mm, 35*mm), loop=180, '
        'source="its datasheet"), then Clip(..., tie=spec)',)),
    Kind("socket", "terminal block"),
)
