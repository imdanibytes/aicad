# Spatial linkages and out-of-plane flexures: what they would take (2026-10-28)

Mechanisms round two (plan rev 2, item 7) asked for this write-up, not the build. `mech.Linkage` solves links in one
plane, and the flex kit bends leaves in the part's xy only. The chair findings (1) and the gripper findings (4) name
what that leaves out: an X-frame "quad" camp chair, a scissor lift that racks, a car's suspension; a cross-axis pivot,
a wire flexure, twist, and a leaf loaded out of its plane. This note says what each would need in aicad, what can be
reused, and roughly how big it is. Nothing here is built.

## Spatial linkages

### What changes

1. **A link's pose is six numbers, not three.** Each link's frame gets a position and a rotation in the assembly's
   axes. The rotation is best carried as a unit quaternion or as a rotation vector updated incrementally (Newton steps
   compose a small rotation onto the last pose), never as Euler angles, which lock.
2. **Joints are more than pins.** Each joint removes some of the six relative freedoms:
   - revolute (a pin with an axis): 5 constraints;
   - prismatic (a slide): 5;
   - cylindrical (a pin that also slides): 4;
   - universal (a Hooke joint): 4;
   - spherical (a ball joint, a rod end): 3;
   - planar contact: 3.

   A `Joint(kind, a, frame_a, b, frame_b)` would replace `Pin(a, pa, b, pb)`, each side's frame a point and an axis in
   that link's own frame (a port: `self.rear.port("a")`, which the kit already has).
3. **Mobility.** The Grübler-Kutzbach count, `6(n - 1) - Σ(6 - f)`, replaces `3(links - 1) = 2 pins + 1`. Unlike the
   planar count, it is often wrong in practice: many useful spatial mechanisms are over-constrained (the Bennett
   linkage, a parallelogram whose pins are all parallel, the quad chair's scissors, whose joints line up by design).
   The solve must not refuse a linkage on the count alone. It should read the Jacobian's rank at the build pose
   instead, and say "over-constrained by k: it moves only because its axes line up; a small misalignment locks it".
   That warning matters for a real build: a quad chair with sloppy rivets works, one with tight ones binds.
4. **The solve.** It is the same as `Linkage`'s, and the planar code's structure carries over unchanged:
   - Newton's method on the loop closure (each joint's constraint rows);
   - the drive a joint's own coordinate;
   - followed from the build pose in small steps, halving a step that jumps branch;
   - the conditioning read for a toggle.

   With quaternions, the Jacobian is taken in the tangent space (three columns a link's rotation) and each step is
   applied by composing the rotation, keeping the quaternion unit. A redundant (over-constrained) system is solved by
   least squares (the planar `_solve` already uses the normal equations), with its residual checked.
5. **The motion kind.** The kernel's sweep needs a general rigid motion: a rotation about an axis through a point,
   then a shift. `checks.Composed(Rotate, Shift)` nearly is one. A `Spatial(rotation matrix, shift, frame)` motion
   would replace `Planar`, and `_motion_trsf` would turn it into a `gp_Trsf` directly.

   The bisection bound generalises as `|ω|·reach + |v|`: each link's fastest angular rate and its frame's speed per
   unit of the range, read from the solve, as `Linkage.rates` does now. What is lost is the planar quick proof (two
   parts on different layers along the normal are apart at any pose). The quad chair's 4 x 4 crossing tubes would
   all be swept, so its sweep costs more than the chair's 36 pairs.
6. **Statics.** `stands` would become six equations a link, and each joint passes the forces its constraints
   hold: a revolute five, a spherical three. A foot is a push and two grips. The null-space handling for a chair on
   four feet, with one unknown over in the plane, grows: a quad chair on four feet is statically indeterminate in 3D
   (three unknowns over). The planar "least grip ratio" rule then needs a quadratic programme, or the assumption of
   equal shares (state it).
7. **Synthesis.** Spatial synthesis is research-grade:
   - The RSSR function generator (Suh and Radcliffe, Kinematics and Mechanisms Design, 1978) has a closed form
     for three to five precision points.
   - Motion generation through spatial poses (Burmester's theory generalised by Roth, and the Bennett
     linkage's) is not something to build without a user who needs it.
   - The grid search of `Linkage.synthesise` would extend to RSSR without new theory: search the two spheres'
     centres, check every position by the solve, rank by the transmission angle in 3D.

### What it would take

- **Small:** the motion kind, `Spatial`, and its `_motion_trsf` and bisection bound (a day); animation reads it
  for free.
- **Medium:** `Joint` kinds, the 6-DOF solve with quaternions, the rank-based mobility check, and the sweep's pairs
  (no layer proof) (three to five days, with the fuzz tests: a Bennett linkage's closed form and a spherical
  four-bar's analytic angles are good oracles).
- **Medium:** 3D statics for `stands` (two to three days); the indeterminate feet need a stated rule.
- **Test object:** the X-frame quad camp chair, the one the chair thread passed over. Its scissors and arm links
  are spherical-ish (rivets with play). It would test the over-constraint warning, the 3D sweep and the statics.

## Out-of-plane flexures

### What changes

1. **The beam element.** Each leaf element must become a 3D co-rotational beam: 12 dofs (three translations and three
   rotations at each end), Crisfield vol. 2 ch. 17, or Battini and Pacoste's formulation. Its stiffness adds torsion
   (GJ/L) and bending about the leaf's weak and strong axes. The planar element's structure carries over: a local
   frame following the chord, and the deformation measured from it. Rotations in 3D do not add, so the node rotations
   need the same incremental-rotation-vector update as the spatial linkage.
2. **The section.** A leaf of thickness t and depth b:
   - bends about its weak axis with I = b·t³/12 (now);
   - bends about its strong axis with b³·t/12 (now ignored: it is what makes a leaf a guide);
   - twists with J ≈ b·t³/3·(1 − 0.63 t/b) (Saint-Venant, a thin rectangle).

   A cross-axis pivot (two leaves crossing at right angles, as in a Wittrick or Haberland hinge) and a wire flexure
   (a round section, I = J/2 = πd⁴/64) are then two declarations, not new solvers.
3. **The bodies.** Six dofs each, like the spatial linkage's links. The drive, the stops and the jaws become 3D
   points and directions. The existing `Stop` contact carries over, as a unilateral constraint along a 3D normal.
4. **New failure modes to check:**
   - **Lateral-torsional buckling** of a thin deep leaf bent about its weak axis by a moment about its strong axis.
     The critical moment is M_cr = (π/L)·√(E·I_weak·G·J) for a simply supported strip (Timoshenko and Gere, Theory of
     Elastic Stability, §6.2). It is a real way a leaf guide fails under an off-axis load, and the planar kit cannot
     see it.
   - **Torsion's shear stress**, τ = T·t/J, read with the bending stress (von Mises at the surface).
   - **Parasitic motion** (a leaf pivot's axis shifting as it turns), which a precise mechanism specifies. A 3D solve
     reports it at no extra cost.
5. **Printing.** An out-of-plane leaf is no longer in the layers whatever the print direction. Some leaves of a
   cross-axis pivot bend across the layers, which the kit now fails (`flex print`, the across-layer rule). The check
   would need the printed material's strength across the layers in bending, and a fatigue curve for it. aicad has
   neither: Kim and Huang's PETG data is along the layers. So out-of-plane printed flexures would ship with that
   check warning, honestly, until there is data.
6. **Contact and rolling.** A rolling-contact joint (a CORE joint, or a cross-axis rolling hinge) needs contact
   between curved bodies, not points. That is a separate solver, not part of this.

### What it would take

- **Large:** the 3D co-rotational element, 6-DOF bodies and the 3D drive, stops and jaws (one to two weeks with the
  oracles below). The kernel's pieces, clearance and print checks would read 3D bodies; the leaf drawing (offset
  B-spline sides) becomes a swept section along a 3D centreline, which aicad's path sweeps (`Sweep` along a 3D
  path, 2026-10-27) already make.
- **Medium:** lateral-torsional buckling and torsion stress in `flex_rules`, each on its source (two days).
- **Oracles for tests:**
  - a cantilever twisted (T·L/(G·J));
  - a strip's lateral-torsional buckling load;
  - the cross-axis pivot's rotational stiffness and centre shift (Wittrick 1948; Jensen and Howell 2002);
  - the planar results reproduced exactly when everything lies in the plane (a metamorphic test).
- **Test object:** a printed cross-axis pivot, or a two-axis flexure gimbal (a mirror mount), which no planar kit
  can model.

## Recommendation

Build the spatial linkage first. It reuses most of what exists (the solve's structure, `Catch`, `holds`, `folds`,
animation and the sweep's engine), and its test object, the quad chair, was the chair thread's other option. Leave
out-of-plane flexures until a user needs one. The element is a large job, and the printed material data to check
it with does not exist yet.
