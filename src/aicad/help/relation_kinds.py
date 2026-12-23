"""`aicad help relations` (relations spec `2026-12-03-aicad-relations-design.md`, W1): the page, registered in
`aicad.help.pages._CORE_TOPICS`. The kits' kinds are read from the registry (`aicad.kit.kits()`), so the core names
none."""
from textwrap import wrap

from aicad.kit import every_kit


def relations_text() -> str:
    """`aicad help relations`: the core's kinds, then each registered kit's (`Kit.relation_kinds`, in load order)."""
    lines = [line for kit in every_kit() for k in kit.relation_kinds
             for line in wrap(f"{k.name:<10} the {kit.name} kit's: {k.help}", 118, initial_indent="    ",
                              subsequent_indent=" " * 15)]
    return _PAGE.replace("{kit_kinds}", "\n".join(lines) or "    (none loaded)")


_PAGE = """relations: what two parts are to each other, recorded once and read by every check (W1)

Where a part sits (.at(), joint(), attach()) says nothing of what it is to its neighbours: a bolt in its tapped hole,
a pin pressed into its bore, a journal turning in its shell, a cover resting on a base. A relation records that once,
and parts-overlap, thread-engagement, screw_fits, mech.fits_ok, the build order and the mechanisms read it instead of
each guessing again from geometry.

Kinds (aicad.core.relations.KINDS), each: what it leaves the pair free to do; the overlap it explains; whether the
build order takes the pair apart as one join; fit= where it takes one
  rests    lifts off against along     none: they touch                         not joined
  turns    turns about the shared axis none: a running clearance                not joined   fit=
  slides   slides along the axis       none                                     not joined   fit=
  press    nothing                     the rounds' interference band            pressed on   fit=
  thread   screws along its axis       the thread's band over its engagement    screwed in   fit=
  seal     nothing                     its squeeze (read by its gland)          not joined
  bonded   nothing                     none: a glue line                        glued
  A kit adds its own (Kit(relation_kinds=(RelationKind(...),)), aicad help kits), known once the kit is loaded:
{kit_kinds}

Declaring one, in an assembly's build()
  relate(a, b, kind, *, fit=None, along=None)
    relate(self.stud.thread, self.block.taps[2], "thread")      a stud end in one tapped hole of four
    relate(self.pin, self.lever.bore, "press", fit="H7/p6")      a dowel pressed into its bore
    relate(self.head.cover, self.head.body.top, "rests")         ends at any depth below this assembly
    relate(self.keeper, self.stem, "rests", along="-y")          it settled along -y: it comes off along +y
  An end is a part, a feature (self.block.taps, a Thread), one hole of a pattern (taps[2]), a face ref or a port,
  each on a part at any depth below the assembly, the two on different parts. fit= an ISO 286 class pair ("H7/p6"),
  a clearance or interference (a length), or a reader's name ("bearing": a mech.PlainBearing judges it); along= the
  way a rests part settled ("-z", or (x, y, z), in this assembly's axes).
  joint(..., kind="press", fit="H7/p6") and attach(..., kind="rests") make a placement a relation too.
  rests(part, on=[faces], along="-z", *, tilt=None, travel=50mm): a pose from contact. A direct child placed by .at()
    clear of its supports moves along along= until it touches the faces on= (refs, features or parts at any depth);
    with tilt= (an axis through its origin) it is a rocker on two groups, on=[[left], [right]], moved and turned until
    it touches both. Solved on the meshes, refined on the exact geometry to 1e-4mm, supports first (a cycle is
    bad-relation); it records a rests relation per support with its contact points. rest_points(part, on=, frame=) reads
    them in checks(). Nothing touched within travel: rests-no-contact.
  Refused (bad-relation): an unknown kind (the registered ones named); both ends on one part; an end not below the
  assembly; fit= on rests, seal or bonded; along= on a kind that does not lift off; a pair related twice.
  play= and keep= are reserved for the working-contact checks (W7) and refused until those read them.
  An assembly's relations: Part.relations (its joints with a kind, then its relate() calls, in order).

Found by the build (aicad.kernel.related.relations(built), once per build)
  A thread: a threaded end (an aicad.fastener Screw, a part with the threaded trait: a plug, a spark plug, a stud's
    end; any Thread feature) coaxial within 0.2mm in a tapped hole, or a Nut's bore, of its own thread, the spans
    overlapping at all. The engaged span is the overlap clipped to the tapped length (thread_length, else the hole's
    depth, else the material a through hole runs through); a nut's span is its height m, entered from the side the
    screw comes from (a cap nut only at its open end). Two different threads on one axis are no relation: their
    overlap stays a parts-overlap, naming the mismatch. threads_mate(screw, nut) declares its pair's relation for
    the check run.
  A bearing: the mech kit's finder, a round coaxial within 0.1mm in a BearingShell's bore, turns, fit="bearing".
  A kit's finders (Kit(relation_finders=...)) run after the core's; a pair related before is left out.

The readers
  parts-overlap   a related pair is read less its kind's zone: thread, a cylinder of the major radius + 0.05mm over
                  the engaged span and a pitch each way (and a tapped hole's bore to its drilled depth); press, a
                  radial band about each shared round, the fit's most interference + 0.05mm each side, over its span;
                  a kind with no zone (seal, a kit's) explains the whole overlap of its own two parts only. What is
                  left warns, naming the relation and the features past it.
  thread-engagement (lint, warning) every thread relation: at least 1·d in a tapped hole (or the whole tapped
                  thread where shorter; a part's thread_least() where it states its own, as a plug's), never past a
                  blind hole's thread (bottoming out), a nut's whole thread engaged with a pitch past its far face.
  screw_fits      pairs each through hole with its coaxial tapped hole before it counts.
  mech.fits_ok    rounds a fit="bearing" relation covers are left to the bearing; a relation's class pair judges the
                  rounds it covers, and a Part.fit mark that disagrees fails naming both.
  build order     joined kinds are joins, each step said by its kind ("pressed into", "screwed into", "glued to");
                  a pair overlapping as a sweep starts blocks unless a relation's zone or an allow explains it, or
                  the way draws it out (a cutter lifted out of the spoilboard it stands in); a mover tries its
                  relations' free ways first (a rests part off against along, a thread out of its tapped end).
  rests-on-edge   (lint, warning) a rests() part whose contact is within 0.05mm of a support face's real edge.
  mechanisms      mech.Linkage and mech.CamDrive take links and followers at any depth below the assembly making
                  them (their frame); a nested link is placed by its own sub-assembly where the solve stands it,
                  read from the parent's param through the kit's closed forms (mech.slider_crank, lobe.reach),
                  checked by linkage-pose (two nested links a pin or slide joins at one lift), and exports and animates.

Not yet: seals as relations (W8), play and keep's working-contact readers (W7), rests per pose (W2).
Names: aicad help relate, aicad help rests, aicad help rest_points; lints: aicad help lints."""
