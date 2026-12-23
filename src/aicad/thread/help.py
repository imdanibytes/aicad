"""`aicad help threads` (G2a spec §4): the thread vocabulary's reference, the text the CLI prints and the MCP
resource `aicad://reference/threads` serves. Every snippet is built, and every number checked against
`aicad.thread`, by `tests/threads/test_discovery.py`. Pure Python: never imports OCP or `aicad.kernel`."""

_LINES = (
    "aicad threads: modelled screw threads (from aicad import thread, Thread, Holes, hole, threads_mate)",
    "",
    "Specs (aicad.thread: values, every number with its source)",
    '  M10 = thread.metric("M10")   ISO 68-1 basic profile, ISO 262 coarse pitch (M3 0.5 ... M10 1.5 ... M20 2.5): '
    'M10x1.5; thread.metric("M10x1.25") a fine pitch; hand="left"',
    '  thread.trapezoidal("Tr10x2")   ISO 2904: 30deg, depth P/2, a lead screw\'s',
    '  thread.pipe("G3/4")   ISO 228-1 (BSPP, hose taps and fittings): 55deg Whitworth, depth 0.640327P, G1/16 to G2; '
    "hole.tapped takes the standard's drill; class A on the drawing (aicad help fluid)",
    '  R34 = thread.pipe("R3/4")   ISO 7-1\'s sealing taper (BSPT): G\'s form and gauge-plane diameters, taper 1:16 '
    'on diameter, R34.gauge_length 9.5mm, R34.useful_length 14.5mm (its least thread); its sockets '
    'thread.pipe("Rc3/4") (taper, tap drill 23.75mm) and thread.pipe("Rp3/4") (parallel, 24mm); R1/16 to R2',
    '  NPT34 = thread.npt("3/4")   ASME B1.20.1, "3/4-14 NPT" (thread.pipe("3/4-14 NPT") too): 60deg, taper 1:16, '
    "height 0.8P, NPT34.e0 (E0), NPT34.gauge_length 8.611mm (L1, hand-tight), NPT34.useful_length 13.861mm (L2), "
    "tap drill 59/64in 23.416mm (without a taper reamer); 1/16 to 2",
    '  NH34 = thread.nh("3/4")   ASME B1.20.7, "3/4-11.5 NH", the US garden hose thread: parallel, ISO 68-1\'s 60deg '
    "basic profile, class 2A/2B (2A's allowance 0.254mm), modelled and printed like a metric thread",
    '  UNF34 = thread.unified("3/4-16 UNF")   ASME B1.1 Unified fine, 1/4-28 to 1-12: the 60deg Unified form, '
    "classes 2A/2B, its 75% tap drill (11/16in, 17.46mm): a spin-on oil filter's thread, modelled like a metric one",
    "  M10.pitch_d 9.026mm, M10.minor_d 8.376mm (D1), M10.flank_angle 30deg (half the 60deg thread angle), "
    "M10.depth 0.812mm",
    "  NUT = thread.nut_hex(M10)   ISO 4032 (M3 to M20): 16mm across flats, 8.4mm thick: "
    "Extrude(Sketch.polygon(6, across_flats=NUT.across_flats), NUT.thickness)",
    "",
    "Printing ([fits] thread in project.toml)",
    "  on an FDM part a screw's thread moves [fits] thread (default 0.2mm) toward its axis and a nut's away from it: "
    "a window of play of about 100deg of a turn at M10; raise it if prints bind (M8 and up have room), lower it if "
    "they rattle",
    "  below M5 on FDM is refused (bad-thread): printed threads below M5 do not hold; use hole.insert(...) or a pilot; "
    "M5 warns (printed-thread-small): M6 and up print reliably",
    "  at 0.2mm a side the radial overlap left is small on small threads: M5 8%, M6 26%, M8 41%, M10 51% of the "
    "thread's depth; M8 and up hold more",
    "  threads_mate needs a quarter of the depth, so [fits] thread at most M5 0.16mm, M6 0.20mm (at its limit at "
    "the default), M8 0.25mm, M10 0.30mm: if a pair may need more clearance, M8 or larger",
    "  print a thread's axis vertical; a 60deg thread's flanks are 30deg off the bed: "
    'self.allow("potential-overhang", on=self.thread, reason="a 60deg thread\'s flank, as on any printed screw")',
    "  any other process: the basic profile, and the class to put on the drawing (6g/6H; 7e/7H for Tr; A for G)",
    "",
    "An external thread",
    "  self.thread = Thread(M10, 15*mm).on(self.knob.top)   a core at the minor diameter and the tooth along a true "
    "helix, 15mm along the face's n; bevel=True cuts 45deg lead-ins at both ends",
    "  faces: side, flank, start, end (and bevel); never a pattern; at least two pitches long (and two depths more "
    "with bevel=True)",
    "  a taper, Thread(R34, 15*mm).on(self.collar.top), is drawn as its cone (cosmetic: no tooth): the major "
    "diameter 1:16, its small end (the pipe's end) at end, its large end at start, R34.major_d at the gauge plane "
    "gauge_length in from end; at least gauge_length long, no bevel; faces side, start, end",
    "",
    "An internal thread",
    "  self.tapped = Holes(hole.tapped(M10)).through(self.body.end)   on FDM: the bore at D1 + 2 x [fits] thread (no "
    "[fits] hole: the thread's own clearance), the thread cut along a true helix, a 90deg countersink at each open "
    "end (so the screw starts)",
    "  a catalog screw works too, hole.tapped(M6); on a machined part hole.tapped stays cosmetic (the tap drill, the "
    "thread as metadata) unless hole.tapped(M10, modelled=True) (class 6H); modelled=False on FDM is refused "
    "(bad-hole: a print takes no tap)",
    '  hole.tapped(thread.pipe("Rc3/4")), hole.tapped(NPT34): cosmetic always (the table\'s tap drill, the thread '
    "as metadata; modelled=True refused); an R is not tapped (its sockets are Rc and Rp); an Rp may be "
    "modelled=True",
    "  a sealing pipe thread (R, Rc, Rp, NPT) is not printed (bad-thread): on a print use a G thread and an O-ring "
    "or gasket (aicad help fluid), or a brass insert",
    "",
    "Proving a pair mates (in the assembly's checks())",
    "  yield threads_mate(self.screw.thread, self.nut.tapped)   a Thread of one child, a tapped Holes of another: "
    "coaxial within 0.05mm and one thread; the screw's crest over the nut's bore by at least a quarter of the "
    "thread's depth; engaged at least 0.8·d along the axis (both typical, for a printed nut); else threads-misfit, "
    "naming the fix; threads_mate(..., engagement=9 * mm) sets the least engagement where a strength check sets it "
    "(fluid.thread_holds_ok)",
    "  then clear over at least 20deg of a turn: the screw's phase is searched, not computed: 36 rotations of the "
    "built screw about its axis; the failure, threads-interfere, names the window, the worst phase and the "
    "clearance to add",
    "  its pass names the turn to build the screw at, the clear window's middle: Thread(...).on(face, turn=20deg) "
    "(now 180deg); the model is built at one phase, so build it there: a static no_interference(self.screw, "
    "self.nut) of a pair that passes threads_mate but overlaps as built fails naming that turn",
    "  a trapezoidal pair's window is narrower at one clearance (its 15deg flanks): Tr10x2 about 30deg at 0.2mm, "
    "M10 about 100deg",
    "  a sealing pair (R into Rc or Rp, NPT into NPT) passes by its standard (no class: gauged at the gauge plane, "
    "+/-1 turn), engaged at least its gauge_length (ISO 7-1's gauge length, NPT's L1) unless engagement= says; "
    "R with NPT (55deg against 60deg), R into G and an Rc as the screw are threads-misfit; NH mates NH by class "
    "2A/2B",
    "",
    "A screw that clamps (aicad.thread.power: a vise's, a press's)",
    "  thread.clamp_force(TR16, torque=26.7*N*m, friction=0.15, collar=22*mm)   the power-screw equation, F = T / "
    "(d2/2 tan(phi + rho') + mu_c r_c): phi the lead angle, rho' = atan(mu / cos(the flank's half-angle)), r_c the "
    "thrust collar's mean radius (collar=None: a thrust bearing); Tr16x4 at 26.7N·m: 7.86kN",
    "  yield from thread.clamp_checks(TR16, torque=, rated=5*kN, peak=, collar=, engaged=50*mm, free_length=, "
    'screw="steel", nut="grey_iron")   the force at the hand torque against the rated one; at the peak torque the '
    "root section at the screw's d3 (TR16.screw_minor_d: ISO 2904's d - P - 2a_c, 11.5mm; ISO 724's d - 1.22687P "
    "for metric; axial and the thread's torque, von Mises against yield), the threads' shear over the engaged "
    "length (screw at d3, nut at its major) and, with free_length, the screw's buckling (Euler or "
    "Johnson, ends \"pinned\" or \"fixed-free\")",
    "  engaged=thread.engaged(self.screw.thread, self.jaw.nut, over=slide)   the least thread the pair engages over a "
    "motion's range, read from the model (over=None: as built); mech.turns_ok itself fails a sweep that runs a nut "
    "off its screw",
    "",
    "The primitive underneath",
    '  HelicalSweep(profile, pitch, length, hand="right", cut=False, starts=1).on(face): a Sketch drawn in the axial '
    "half-plane (u the radius > 0, v along the axis) swept along a true helix; faces flank, ends",
    "  every helical feature (Thread, hole.tapped, HelicalSweep, mech.Worm) stays 0.01mm inside its stock and is "
    "checked against its Pappus volume; OpenCascade's seam-phase failure (OCCT-043) is rebuilt one turn per solid, "
    "else feature-failed naming the guard",
    "",
    "Refusals",
    "  bad-thread: an unknown designation (it lists the sizes); below M5 on FDM; a Thread under two pitches long, a "
    "tapped hole with under two pitches of material; an inch screw modelled",
    "  not in aicad yet: UNF, the fire-hose NH sizes (only the garden hose's 3/4-11.5 NH), a modelled taper's "
    "tooth (a taper is its cone)",
    "",
    "Drawings",
    '  an external thread\'s callout: "M10×1.5-6g", "G3/4A", "R3/4", "3/4-14 NPT", "3/4-11.5 NH-2A"; a tapped '
    'hole\'s: "Rc3/4 THRU, tap drill ⌀23.75 THRU"',
)


def threads_text() -> str:
    """The text of `aicad help threads` and of `aicad://reference/threads` (no trailing newline)."""
    return "\n".join(_LINES)
