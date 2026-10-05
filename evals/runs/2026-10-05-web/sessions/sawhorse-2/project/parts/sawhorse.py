"""A pair of sawhorses from ordinary 2x4 pine, for cutting sheets of plywood in the driveway.

Intake (the user's words: "A pair of sawhorses from ordinary 2x4 timber so I can cut sheets of plywood in the
driveway. They need to be about 700mm high, take my weight leaning on a board across them, and not wobble or fold
under me."):
- purpose: two sawhorses that carry a sheet of plywood (or a board) while it is cut, outdoors on a driveway (given);
- what it carries: a person's weight leaning on a board laid across both horses (given). Sized for a 100kg user
  with a 1.5 factor, 1500N, all of it on one horse, with a sideways push of 20% of that at the top (assumed);
- plain or fancy: plain, "ordinary 2x4 timber" (given), so the plainest conventional sawhorse: a top beam, four
  splayed legs, braces; fixed, not folding (given: "not fold");
- height: about 700mm (given), taken as 700mm floor to the top of the beam, which is where the board rests;
- material: pine 2x4, 38 x 89mm finished (given as "2x4"; the metric size assumed from
  https://en.wikipedia.org/wiki/Dimensional_lumber); project.toml gives pine to every part;
- process: furniture-grade carpentry with a hand saw or circular saw, drill and screwdriver (assumed), so
  process = "none";
- fixings: wood screws and exterior wood glue, used outdoors (assumed; given only "from 2x4 timber");
- beam length: 900mm, the usual 36in beam, and the two horses 1200mm apart centre to centre so a 1220mm-wide sheet
  rests across both with its length over them (assumed; https://plankbuild.com/blog/how-to-build-sawhorses/ : "approximately
  4 feet apart for full 4x8 plywood sheets");
- leg splay: 15deg across and 15deg along the beam, a compound splay (assumed; the usual 15deg in
  https://plankbuild.com/blog/how-to-build-sawhorses/ and https://www.finehomebuilding.com/forum/buildin-me-sum-sawhorses);
- must not come apart: no (it is fixed); not folding.

Options considered (aicad compare parts/horse.py --option "compound parts/horse.py"
--option "across-only parts/horse.py -o splay_x=0deg"; -o takes an Angle param, so these two differ in a splay angle):
1. Compound splay (chosen): each leg leans 15deg across the beam and 15deg along it, its top notched into the beam's
   face, a rail across each pair of legs and a stretcher lengthwise over the rails. compare: 1238 x 484 x 700mm,
   10.2kg a horse, 8 parts, 16/16 checks. The feet stand 1238mm apart along the beam and 484mm across it.
2. Across-only splay (-o splay_x=0deg): the legs lean 15deg across the beam only, plain A-frames at the ends.
   compare: 900 x 472 x 700mm, 9.5kg, 8 parts, 15/16 checks (the one that fails is the 10 to 20deg splay rule, as
   expected; the two tipping checks pass, its footprint along the beam being the beam's length). Smaller and a little
   lighter, but with the legs upright along the beam only the leg-to-beam joints stop the horse folding lengthwise when
   it is pushed that way. aicad has no folding check, so this is a judgement: rejected for "not fold".
3. Not modelled, from the published plans: legs straddling the beam, flat on its two faces, splayed along the beam
   only (https://plankbuild.com/blog/how-to-build-sawhorses/), with plywood gussets. Its base across the beam is the
   beam's 38mm plus two 38mm legs, 114mm, half-width 57mm: the tipping check as written for the chosen horse needs
   1.5 x 210Nm = 315Nm and this gives 1500N x 57mm = 85Nm (3.7 times short); rejected for "not wobble". aicad cannot
   build it by an -o override either (a leg with no splay across has no room for a rail: the build refuses with
   reference-cardinality), and a plywood gusset is a sheet part I did not model.

Where the design departs from a skill's convention (making-joints is written for boxes and carcasses):
- The wood kit's joints need a square corner (bad-joinery: "beam and leg_0 meet at 179.654deg ... write the joint out
  with meeting() and Cut"), and every joint in a splayed horse is at an angle. The joints are written out with
  meeting() and Cut(), as the skill allows: the beam notched where a leg meets it (10mm, under a third of its 38mm), each
  leg housed where a rail meets it (12.2mm at most, under a third of the leg), each rail housed where the stretcher
  crosses it (12.7mm, a third). The notch is a wedge, not a square dado: its depth falls to nothing 37mm below the top
  because the leg's face slopes away from the beam. The housing in a leg likewise runs from 2.4mm at the rail's lower
  edge to 12.2mm at its upper edge: a rail cut square across its end is housed in a sloping face (a maker would cut
  the rail's ends to the slope; aicad's Cut takes only the overlap).
- A hole sized from a screw: no wood screw is in the catalog, so SCREW is a custom Bolt (5 x 80mm, 5.5mm clearance
  hole) in parts/horse.py; the clearance holes are in the outer leg. The pilot holes into the beam and the rails
  (3mm, drilled by the maker) are not modelled.

Bill of materials for the pair (2 horses; a horse is a top beam, 4 legs, 2 rails, 1 stretcher; all 2x4 pine, 38 x 89mm):
- 2 x 900mm: the top beams, on edge;
- 8 x about 800mm (finished leg 750mm along its axis): the legs, mitred 15deg at foot and top and sawn to the
  compound angle of the splay so the foot lies flat on the floor and the top flush with the beam's top;
- 4 x 285mm: the rails, one across each pair of legs, flat, 230mm up to their middle;
- 2 x 1112mm: the stretchers, flat, over the rails;
- 32 x 5 x 80mm exterior wood screws: 4 per leg, 2 into the beam and 2 through the leg into the rail's end;
- exterior wood glue on every joint.

Not modelled and not checked: the pilot holes, the glue, the grain (it runs along every board), wood movement, the
finish. Mass: 10.2kg a horse.
"""
from aicad import Assembly, Length, deg, gap, mm, no_interference
from parts.horse import Horse


class Sawhorses(Assembly):
    spacing: Length = 1200 * mm  # centre to centre of the two beams (assumed: a sheet of plywood spans both)

    def build(self):
        self.horse_a = Horse().at(0 * mm, -self.spacing / 2)
        self.horse_b = Horse().at(0 * mm, self.spacing / 2, turn=180 * deg)  # turned, so its beam side faces the first

    def checks(self):
        yield gap(self.horse_a.beam_side, self.horse_b.beam_side, at_least=1100 * mm, at_most=1250 * mm)
        yield no_interference(self.horse_a, self.horse_b)


__main_part__ = Sawhorses
