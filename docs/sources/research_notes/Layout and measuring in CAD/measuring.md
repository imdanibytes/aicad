# Measuring and inspecting CAD models, and reporting failures (notes for `aicad measure` and failure messages)

Provenance legend used below:
- **[fetched]** page text was fetched and read in this session.
- **[search-summary]** fact comes only from a web-search result summary; the page itself was not read (several vendor help sites, SolidWorks help and the FreeCAD wiki, returned navigation-only or "Access Denied" pages when fetched).
- **[local-source]** read from the installed build123d 0.13.0 in `/Users/danibytes/workspace/aicad/.venv/lib/python3.14/site-packages/build123d/` (the same code lives upstream at https://github.com/gumyr/build123d/tree/dev/src/build123d/topology; the upstream URL was not itself fetched, and the installed copy may differ slightly from the dev branch).
- **[fetched-LLM-digest]** the fetch tool returns an LLM digest of the page; where a digest looked generic or possibly inexact it is flagged.

---

## 1. Measure tools in CAD systems: what can be selected, what is reported, how cylindrical vs non-cylindrical faces are handled

### Takeaway
Every mainstream tool lets the user pick a face, edge, vertex, body or (assembly) component, and decides what to report from the **kind of geometry picked**: a circle, arc or cylinder is reduced to its **axis/centre**, with an explicit choice of center-to-center / minimum / maximum distance, while a non-circular face yields only area and loop length, and a two-entity pick yields a shortest distance plus X/Y/Z deltas. None of the tools reports a "diameter" for a non-cylindrical face; they simply do not offer one, and the report is a set of named numbers that depends on entity type.

### Cited Findings

**SolidWorks** (all [search-summary]; the help pages returned only portal navigation on fetch)
- When arcs or circles are selected, the Measure tool offers the distance options Center to Center, Minimum Distance, Maximum Distance and Custom Distance — [SolidWorks Measure PropertyManager (2021)](https://help.solidworks.com/2021/English/SolidWorks/Sldworks/HIDD_MEASURE.htm), via search summary.
- "Show XYZ Measurements" displays dX, dY, dZ between selected entities in the graphics area; clearing it shows only the minimum distance — same source, search summary.
- Two holes or circles report distance plus delta X, Y, Z between centres; a circle reports centre point X, Y, Z and diameter; an arc reports centre X, Y, Z, diameter, arc length and chord length — same source, search summary (also cited from [eDrawings Types of Measurements](https://help.solidworks.com/2018/English/eDrawings/c_Types_of_Measurements.htm), search listing only).

**Fusion** (Autodesk help, Measure reference)
- Selection Filter modes: Face/Edge/Vertex, Body Priority, Component Priority — [Fusion Measure reference](https://help.autodesk.com/cloudhelp/ENU/Fusion-Model/files/GUID-D070A3CB-729F-410F-9DA4-D9DF7F4D55B5.htm) [fetched-LLM-digest].
- Results depend on type: open edge -> Length only; circular edge -> Length, Radius, Diameter, centre X/Y/Z; non-circular ("square") face -> Area and Loop Length; cylindrical or filleted face -> Radius, Diameter, Area, Loop Length; circular face -> Area, Loop Length, centre position — same source [fetched-LLM-digest].
- Distance "displays the shortest distance between the two selected objects"; Angle is for "two 2D objects on non-parallel planes"; **XYZ Delta is "Available for Vertex selection type only"** — same source [fetched-LLM-digest]. (Search summary agrees: [Fusion Measure objects](https://help.autodesk.com/cloudhelp/ENU/Fusion-Model/files/SLD-MEASURE.htm), [search-summary].)
- Clicking a value in the dialog copies it to the clipboard; precision and secondary units are settings — same Fusion reference [fetched-LLM-digest].

**Onshape**
- Selectable: faces, edges, vertices in Part Studios and Assemblies, plus sketches, parts, assemblies, curves, surfaces; in drawings points, lines, arcs, circles — [Onshape Measure (Part Studio)](https://cad.onshape.com/help/Content/measure-ps.htm) [fetched-LLM-digest].
- Reports center-to-center, maximum-to-maximum and minimum-to-minimum distances plus individual X, Y, Z components; circle/arc diameter, arc radius, surface area, edge length or circle circumference; angle between perpendicular axes, face tangent angle and curvature deviation; centre X/Y/Z of an arc or circle and location of a point/vertex/mate connector — same source [fetched-LLM-digest].
- "When measuring to the center of a circle, you can select a planar face, edge, or edge of a cylinder" — same source [fetched-LLM-digest]. Multiple selections report total surface area of faces and total length of edges — same source.
- Visual encoding: Center, Max, Min shown as a bold black dotted line; X, Y, Z as red, green, blue dotted lines — [Onshape tech tip: Measure tool](https://www.onshape.com/cad-blog/tech-tip-how-to-use-onshapes-measure-tool) [search-summary].

**Inventor** (Autodesk 2026 help)
- Selectable: edges, cylindrical faces or circles, arcs, points, lines/axes, splines and any surface; in assemblies, components — [Inventor Measure](https://help.autodesk.com/cloudhelp/2026/ENU/Inventor-Help/files/GUID-1805AB8F-F782-4B24-A332-B4F2E10A3D00.htm) [fetched-LLM-digest].
- Measures: edge length, diameter/radius of cylindrical geometry, point position vs. the axes, distance between elements, arc length, angles between lines or planes, area and loop, mass for components — same source.
- For circles/cylinders "the panel displays multiple distance options simultaneously": Minimum Distance and Center-to-Center together, and a Maximum Distance option appears "when measuring two same-plane geometries including circles or arcs" — same source [fetched-LLM-digest]. Position results include "delta position relative to the first point" — same source.

**FreeCAD (1.0+ Unified Measurement Facility)**
- Modes: Distance, Distance Free, Angle, Length, Position, Area, Radius; Auto mode picks the mode from the selection; the result appears in the task panel Result field and as a 3D label — [Std Measure](https://wiki.freecad.org/Std_Measure) [search-summary]; the wiki page itself returned "Access Denied" on fetch.
- Auto mode: two points -> Distance, an edge -> Length, a curved arc -> Radius, a face -> Area; "Show Delta" lists per-axis changes (only when points are not aligned on one axis); a documented limitation is that after using Length mode, selecting a hole still returns a length metric and the user must switch mode manually — [FreeCAD blog, Tips for the Measuring Tool (2026-05-15)](https://blog.freecad.org/2026/05/15/tutorial-tips-for-the-measuring-tool/) [fetched-LLM-digest].
- Radius mode is documented as applying to "circular/arc edges or cylindrical/circular faces" — Std Measure, [search-summary].

**Onshape FeatureScript (programmatic evaluators)**
- `evDistance(context is Context, map) returns DistanceResult` — "Calculates the distance between two entities or a point and an entity"; `evBox3d(context is Context, map) returns Box3d` — 3D bounding box; `evArea`, `evVolume`, `evMassProperties` (centre of mass, volume, surface area); `evAxis` (axis of cylindrical/conical faces); `evPlane` ("For planar faces, returns the plane geometry. For cylindrical faces, 'returns the axis as a line.'"); `evSurfaceDefinition`, `evCurveDefinition` — [Onshape FeatureScript library reference](https://cad.onshape.com/FsDoc/library.html) **[fetched-LLM-digest; the digest looks generic (parameter names given as `map`, not exact, and the evPlane line looks wrong), so treat signatures as unverified and confirm against the real FsDoc before quoting]**.
- Forum discussion confirms `evDistance` exists for parts, faces, points, and `evBox3d` — [Onshape forum: evDistance cant resolve entities](https://forum.onshape.com/discussion/25951/evdistance-cant-resolve-entities) [search-summary].

### Inferences
- Common design pattern: **the tool names which number it is reporting** (centre-to-centre, minimum, maximum, loop length, area) rather than refusing; and it decides by geometry type. An agent-facing `measure` that refuses "a feature" or "a D-shaft has no single diameter" would match the tools better by offering the set of derived quantities available for that entity (e.g. for a D-shaft face set: axis, circular-arc radius of the round part, flat-to-axis distance, bounding extents) and naming each, rather than failing.
- Fusion's rule that XYZ delta exists only for vertex selections, and SolidWorks's/Onshape's "centre" variant for circles, show that per-axis deltas are well-defined only between points; for cylinders the point is the axis/centre. A measure API could always reduce a cylindrical face/edge to its axis point (nearest to the other entity) for deltas.
- Fusion/Inventor list result fields per geometry type (edge: length; circular edge: length/radius/diameter/centre; face: area + loop length). That per-type menu is a natural model for a structured `measure` output ("what you can ask of this entity").

### Gaps
- SolidWorks help pages (2021, 2018) returned only navigation on fetch, so SolidWorks details are search-summary only; exact wording of options (e.g., "Projected On", "Use custom unit/precision") was not verified.
- FreeCAD wiki and Quantity pages were blocked by an anti-bot page ("Access Denied"); the FreeCAD Measure internals (how it treats non-circular cylindrical faces, e.g. D-shaft) were not found.
- Exact FeatureScript signatures, `DistanceResult` fields (e.g. `sides[i].point`, `index`) and `Box3d` fields were not verified; no official page read.
- None of the tools' docs states *why* they don't report a single diameter for a non-cylindrical face; the "why" is inferred from the per-type result tables.

---

## 2. Interference and clearance reports

### Takeaway
Interference tools return a **list of named results, each with a numeric volume** (SolidWorks, Fusion), highlight the selected row in the viewport, and offer knobs to cut noise (ignore small ones, treat coincidence as interference or not, ignore hidden bodies). Clearance tools do the opposite: they report only **failures against a threshold** (minimum acceptable clearance) with the measured value beside each.

### Cited Findings
- SolidWorks Interference Detection: detected interferences are listed under Results with the interference volume beside each listing; right-clicking offers "Ignore all smaller than", "Isolate when done", sort largest-to-smallest and smallest-to-largest; "Treat coincidence as interference" reports coincident entities (e.g. screw head in a counterbore); "Ignore hidden bodies/components" excludes hidden items — [Interference Detection PropertyManager](https://help.solidworks.com/2025/English/SolidWorks/Sldworks/HIDD_DVE_INTERFERENCE.htm) and [SOLIDWORKS Interference Detection (CATI)](https://www.cati.com/?p=132665), both [search-summary]. Also true volume of interference can be shown as a shaded volume — same, [search-summary].
- SolidWorks Clearance Verification: checks minimum distance between selected components and "reports clearances that fail to meet the minimum acceptable clearance"; values less than or equal to the threshold are reported (an option reports only strictly-less); the Results list shows the failing clearance value next to each entry, and selecting an entry highlights it in the viewport; items can be marked Ignore (remembered on later runs); results may be listed by component name — [Clearance Verification PropertyManager](https://help.solidworks.com/2017/English/SolidWorks/sldworks/HIDD_DVE_CLEARANCE.htm) [search-summary].
- Fusion Interference: Inspect > Interference, select bodies/components, Compute; results are a table organised in **groups** with a **Volume** (zero for coincident faces, positive for real overlap) and **Target (Cut) / Tool (Keep)** columns; a "Show All Interferences" checkbox colours groups or lets you click a row to highlight one; "Include Coincident Faces" is opt-in; three outcomes: no interference, zero-volume coincident only, or groups with positive volume — [Fusion: Detect interferences and coincident faces](https://help.autodesk.com/cloudhelp/ENU/Fusion-Model/files/SLD-INTERFERENCE.htm) [fetched-LLM-digest]. The digest says the documentation does not specify centroid display.
- Onshape: community reports say Onshape's built-in interference checking is limited and not as exact as SolidWorks; section view shows overlaps in red — [Onshape forum: interference detection fails](https://forum.onshape.com/discussion/14796/interference-detection-fails) [search-summary].

### Inferences
- Reporting conventions worth borrowing for an agent: (a) one row per interfering pair, (b) a **volume** (a number that is 0 for touching, positive for overlap) rather than just a boolean, (c) an explicit threshold with the reported value beside any failure (clearance shows measured vs. required), (d) a knob for "coincident counts or not", (e) group/name the pair by component/feature path so the agent can act on it.
- Fusion's explicit separation of "zero-volume coincident" from "positive overlap" is a useful third state beyond pass/fail (touching but not overlapping).

### Gaps
- No official Onshape documentation of an interference report was found (assembly "interference" doc not read); Onshape's FeatureScript/API has no confirmed named interference-report format in my sources.
- SolidWorks pages were not read directly (search summaries only); the exact columns of the Results list are not verified.
- Fusion "centroid" not confirmed.

---

## 3. Code-CAD inspection APIs: build123d, CadQuery, OCP

### Takeaway
In build123d, "center" is **type-dependent and defaulted differently per class**: `Shape/Solid/Compound.center()` defaults to **MASS**, `Edge/Wire.center()` and `Face.center()` default to **GEOMETRY**, and for a *planar* face GEOMETRY is computed as the **area centroid of the face as trimmed** (so a face with a hole is shifted off the hole-free centre), whereas for a non-planar face GEOMETRY is the surface point at the middle of the (u,v) parameter range. `CenterOf.BOUNDING_BOX` is the only one that ignores material distribution. Distances use OCCT `BRepExtrema_DistShapeShape`.

### Cited Findings (signatures quoted from installed build123d 0.13.0 [local-source])

Distance and bounding box (`topology/shape_core.py`):
```python
def bounding_box(
    self, tolerance: float | None = None, optimal: bool = True
) -> BoundBox:
    """Create a bounding box for this Shape."""

def closest_points(self, other: Shape | VectorLike) -> tuple[Vector, Vector]:
    """Points on two shapes where the distance between them is minimal"""

def distance(self, other: Shape) -> float:
    """Minimal distance between two shapes"""

def distance_to(self, other: Shape | VectorLike) -> float:
    """Minimal distance between two shapes"""

def distance_to_with_closest_points(
    self, other: Shape | VectorLike
) -> tuple[float, Vector, Vector]:
    """Minimal distance between two shapes and the points on each shape"""

def distances(self, *others: Shape) -> Iterator[float]:
    """Minimal distances to between self and other shapes"""
```
- `distance_to_with_closest_points` loads both shapes into `BRepExtrema_DistShapeShape()`, calls `Perform()`, and returns `Value()`, `PointOnShape1(1)`, `PointOnShape2(1)` — i.e. only the **first** of possibly many equally-near solutions, and it does not check `IsDone()`; `distance` builds `BRepExtrema_DistShapeShape(self.wrapped, other.wrapped).Value()` directly. Empty shapes raise `ValueError("Cannot calculate distance to or from an empty shape")` — [local-source], upstream [shape_core.py](https://github.com/gumyr/build123d/blob/dev/src/build123d/topology/shape_core.py).

`center` per class and `CenterOf`:
```python
class CenterOf(Enum):
    """Center Options"""
    GEOMETRY = auto()
    MASS = auto()
    BOUNDING_BOX = auto()
```
(`build_enums.py`)
- Solid / Compound (`three_d.py`, `composite.py`): `def center(self, center_of: CenterOf = CenterOf.MASS) -> Vector:` — GEOMETRY raises `ValueError("Center of GEOMETRY is not supported for this object")`; MASS uses `GProp_GProps` with the shape-type-specific `BRepGProp.*Properties_s`; otherwise bounding-box centre.
- Edge / Wire (`one_d.py`): `def center(self, center_of: CenterOf = CenterOf.GEOMETRY) -> Vector:` — GEOMETRY = `self.position_at(0.5)` (the **midpoint by parameter along the curve**); MASS = `BRepGProp.LinearProperties_s` centre of mass; BOUNDING_BOX = bbox centre.
- Face (`two_d.py`):
```python
def center(self, center_of: CenterOf = CenterOf.GEOMETRY) -> Vector:
    """Center of Face

    Return the center based on center_of
    ...
```
  Body: if `center_of == MASS` **or** (`GEOMETRY` and `self.is_planar`) -> `BRepGProp.SurfaceProperties_s(...)`; `properties.CentreOfMass()` (the area centroid of the trimmed face, **holes removed**). `BOUNDING_BOX` -> `self.bounding_box().center()`. Non-planar `GEOMETRY` -> mid-(u,v) point `BRepGProp_Face(...).Normal(u_val, v_val, center_point, normal)`. **This is exactly why `face.center` shifts for a face with a hole: the default path for planar faces is the centroid of the face as cut.** A hole-independent alternative in build123d is bounding-box centre or constructing the centre from the hole's own edge `arc_center`.
- `Face.area_without_holes` exists (`two_d.py`, line ~915), `Face.length` / `Face.width` are defined for planar faces only (return `None` otherwise), `Face.radius` returns `None` unless the face is a CYLINDER or SPHERE **and its surface is not a `Geom_RectangularTrimmedSurface`** (so a trimmed cylinder face may report `None`), `Face.axis_of_rotation` returns `None | Axis` ("Get the rotational axis of a cylinder or torus"), `Face.radii` gives torus radii, `Face.is_planar` returns `Plane | None` (works even if `geom_type` is not PLANE) — [local-source `two_d.py`].
- `Edge.arc_center`: `"""center of an underlying circle or ellipse geometry."""`; raises `ValueError(f"{geom_type} has no arc center")` for non-circle/ellipse — [local-source `one_d.py` ~1685]. `Edge.radius`: "Calculate the radius… Raises ValueError: if kernel can not reduce the shape to a circular edge" — [local-source].
- `ShapeList.center()`: "The average of the center of objects within the ShapeList" — arithmetic mean of each member's `center()` (default arg), not area/mass-weighted — [local-source `shape_core.py` ~3421].
- `Shape.volume` / `Shape.area` are properties (`volume` documented "Property returning the volume of 3D objects"; `area` for 2D) — [build123d direct API docs](https://build123d.readthedocs.io/en/latest/direct_api_reference.html) [fetched-LLM-digest, generic].
- `BoundBox` has `center()`, `diagonal`, `size` — [local-source `geometry.py` lines ~1148–1161, ~2287–2369].

CadQuery (signatures from the CadQuery source, `cadquery/occ_impl/shapes.py`; [fetched-LLM-digest of the first 1000 lines]) — [cadquery/occ_impl/shapes.py](https://github.com/CadQuery/cadquery/blob/master/cadquery/occ_impl/shapes.py):
```python
def BoundingBox(self, tolerance: float | None = None) -> BoundBox:
    """Create a bounding box for this Shape."""
def Center(self) -> Vector:
    """Returns the point of the center of mass of this Shape"""
def CenterOfBoundBox(self, tolerance: float | None = None) -> Vector:
    """Center of the bounding box of this shape"""
@staticmethod
def centerOfMass(obj: Shape) -> Vector:
    """Calculates the center of 'mass' of an object."""
```
- CadQuery's `Center()` is **always** centre of mass and bounding-box centre is a separate method, which is simpler than build123d's per-class defaults.

OCCT `BRepExtrema_DistShapeShape` (documentation digest; the header fetch 404'd) — [OCCT refman](https://occt3d.com/dev/doc/refman/html/class_b_rep_extrema___dist_shape_shape.html) [fetched-LLM-digest]:
- Constructors: empty; `(const TopoDS_Shape &Shape1, const TopoDS_Shape &Shape2, ...)` default deflection `Precision::Confusion()`; and one with a `theDeflection`. Methods: `Perform(const Message_ProgressRange&)`, `IsDone()`, `Value()`, `NbSolution()`, `PointOnShape1(N)` / `PointOnShape2(N)`, `SupportOnShape1(N)` / `SupportOnShape2(N)` (vertex/edge/face support), `ParOnEdgeS1(N, double &t)`, `ParOnFaceS1(N, double &u, double &v)`, `InnerSolution()` ("one shape is partially or completely inside a solid"), `SetMultiThread(bool)`.
- Implication: `NbSolution()` can be >1 (e.g. two parallel faces give a whole region of closest points) and `SupportOnShape1/2` tells whether the closest feature is a vertex, edge or face — both are discarded by build123d's wrapper. `InnerSolution()` is the flag for "shape inside the other solid" (when one point lies inside a solid, minimum distance is 0).

OCCT mass properties: `BRepGProp.LinearProperties_s / SurfaceProperties_s / VolumeProperties_s` with `GProp_GProps.CentreOfMass()` and `.Mass()` — as called in build123d source [local-source].

### Inferences
- For `aicad measure`: a face "centre" should be defined explicitly per request. Options available from build123d: area centroid with holes (`center(MASS)`/planar default), centroid ignoring holes (build from `outer_wire` area or use bounding-box centre), bounding-box centre, or the *axis point* from a bore edge's `arc_center`. The Fusion/Onshape pattern (centre of a circle = centre of its arc) corresponds to `Edge.arc_center` / `Face.axis_of_rotation.position`.
- Because `Face.radius` returns `None` for trimmed-surface cylinders, a measure routine should fall back to `axis_of_rotation` plus an edge radius, and for a D-shaft should report arc radius from the circular edge and the flat distance separately.
- Because `distance_to_with_closest_points` keeps only solution 1 and no `SupportOnShape` info, a richer report (is the nearest feature a face/edge/vertex, is it a single point or a contact region, is it zero-distance because of inner overlap) needs a direct `BRepExtrema_DistShapeShape` call.

### Gaps
- Exact OCCT header for `BRepExtrema_DistShapeShape` could not be fetched (404 at the GitHub path used); signatures above are from the Doxygen digest, not quoted headers.
- CadQuery `Volume`, `Area`, `Face.Center`, `distance` signatures were beyond the portion the fetch returned; not verified.
- build123d direct-API documentation page returned only generic summaries; signatures quoted are from the local installed source (0.13.0), which may differ from the doc site at "latest".

---

## 4. Fillet/chamfer failure reporting

### Takeaway
OCCT can name the failing contour/vertex and a coarse reason **for fillets** (`NbFaultyContours`, `FaultyContour`, `NbFaultyVertices`, `FaultyVertex`, `StripeStatus`, `HasResult`/`BadShape`), but **`BRepFilletAPI_MakeChamfer` exposes none of these** in the current header, so a chamfer failure cannot be attributed to an edge by the API; build123d discards what little exists and raises a generic message. Commercial tools mostly say which *feature* failed and give generic advice (reduce size, fewer edges, change order, disable tangent propagation).

### Cited Findings

OCCT `BRepFilletAPI_MakeFillet` (verbatim from the header at [BRepFilletAPI_MakeFillet.hxx](https://raw.githubusercontent.com/Open-Cascade-SAS/OCCT/master/src/ModelingAlgorithms/TKFillet/BRepFilletAPI/BRepFilletAPI_MakeFillet.hxx), fetched):
```cpp
//! returns the status concerning the contour IC in case of error
//! ChFiDS_Ok : the computation is Ok
//! ChFiDS_StartsolFailure : the computation can't start, perhaps the
//! the radius is too big
//! ChFiDS_TwistedSurface : the computation failed because of a twisted
//! surface
//! ChFiDS_WalkingFailure : there is a problem in the walking
//! ChFiDS_Error: other error different from above
Standard_EXPORT ChFiDS_ErrorStatus StripeStatus(const int IC) const;

//! Returns the number of contours where the computation
//! of the fillet failed
Standard_EXPORT int NbFaultyContours() const;

//! for each I in [1.. NbFaultyContours] returns the index IC of
//! the contour where the computation of the fillet failed.
Standard_EXPORT int FaultyContour(const int I) const;

//! returns the number of vertices where the computation failed
Standard_EXPORT int NbFaultyVertices() const;

//! returns the vertex where the computation failed
Standard_EXPORT TopoDS_Vertex FaultyVertex(const int IV) const;

//! returns true if a part of the result has been computed
//! if the filling in a corner failed a shape with a hole is returned
Standard_EXPORT bool HasResult() const;

//! if (HasResult()) returns the partial result
Standard_EXPORT TopoDS_Shape BadShape() const;
```
- Also (same header, doc excerpt): `NbComputedSurfaces(int IC)` — "returns the number of surfaces which have been computed on the contour IC". `Build()` comment: "in the current software release, the following cases are not handled: - the end point of the contour is the point of intersection of 4 or more edges of the shape, or - the intersection of the fillet with a face which limits the contour is not fully contained in this face." — same header (via the [OCCT refman digest](https://occt3d.com/dev/doc/refman/html/class_b_rep_fillet_a_p_i___make_fillet.html)).
- The enum, verbatim: `enum ChFiDS_ErrorStatus { ChFiDS_Ok, ChFiDS_Error, ChFiDS_WalkingFailure, ChFiDS_StartsolFailure, ChFiDS_TwistedSurface };` comment "--- Purpose status concerning the cause of the error" — [ChFiDS_ErrorStatus.hxx](https://raw.githubusercontent.com/Open-Cascade-SAS/OCCT/master/src/ModelingAlgorithms/TKFillet/ChFiDS/ChFiDS_ErrorStatus.hxx).

OCCT `BRepFilletAPI_MakeChamfer` (verbatim header: [BRepFilletAPI_MakeChamfer.hxx](https://raw.githubusercontent.com/Open-Cascade-SAS/OCCT/master/src/ModelingAlgorithms/TKFillet/BRepFilletAPI/BRepFilletAPI_MakeChamfer.hxx)):
- `class BRepFilletAPI_MakeChamfer : public BRepFilletAPI_LocalOperation`. Public methods include `Add(const TopoDS_Edge& E)`, `Add(const double Dis, const TopoDS_Edge& E)`, `Add(const double Dis1, const double Dis2, const TopoDS_Edge& E, const TopoDS_Face& F)`, `AddDA(const double Dis, const double Angle, const TopoDS_Edge& E, const TopoDS_Face& F)`, `NbContours()`, `Contour(const TopoDS_Edge& E)`, `NbEdges(I)`, `Edge(I, J)`, `Length(IC)`, `Closed(IC)`, `Build(const Message_ProgressRange& = Message_ProgressRange())`, `Simulate(IC)`, `Generated/Modified/IsDeleted`, `NbSurf(IC)`, `Sect(IC, IS)`.
- **No `NbFaultyContours`, `FaultyContour`, `NbFaultyVertices`, `FaultyVertex`, `StripeStatus` or `HasResult`** appear in the header as listed by the fetch digest. The Doxygen digest of the class page agrees: "The `Build()` method notes that 'there may be instances where the algorithm fails,' but no explicit failure-reporting methods…" — [OCCT refman: MakeChamfer](https://occt3d.com/dev/doc/refman/html/class_b_rep_fillet_a_p_i___make_chamfer.html) [fetched-LLM-digest]. (Caveat: this is the OCCT master header; the project uses cadquery-ocp 8.0.1.0 per the venv's `cadquery_ocp_novtk-8.0.1.0.0.dist-info`, which may be a different OCCT snapshot. Not verified in OCP's Python stubs.)
- `BRepBuilderAPI_MakeShape::Shape()`: "Raises exception StdFail_NotDone if the shape was not built" — [BRepBuilderAPI_MakeShape.hxx](https://raw.githubusercontent.com/Open-Cascade-SAS/OCCT/master/src/ModelingAlgorithms/TKTopAlgo/BRepBuilderAPI/BRepBuilderAPI_MakeShape.hxx).

build123d wrapper behaviour [local-source `topology/three_d.py`]:
- `Solid.fillet(self, radius: float, edge_list: Iterable[Edge]) -> Solid | Part`: on `StdFail_NotDone` / `Standard_Failure` or `not new_shape.is_valid` raises `ValueError(f"Failed creating a fillet with radius of {radius}, try a smaller value or use max_fillet() to find the largest valid fillet radius")`. It never queries `NbFaultyContours`/`FaultyContour`/`StripeStatus`.
- `Solid.chamfer` raises `ValueError("Failed creating a chamfer, try a smaller length value(s)")` (three_d.py line ~284).
- `Solid.max_fillet(self, edge_list: Iterable[Edge], tolerance=0.1, max_iterations: int = 10) -> float` finds the largest valid radius by recursive binary search: "Find the largest fillet radius for the given Shape and edges with a recursive binary search." Raises `RuntimeError` ("Failed to find the max value within {tolerance} in {max_iterations}") — there is **no `max_chamfer`** in this build.

Commercial tools:
- Fusion: the message is "The fillet/chamfer could not be created at the requested size. This might be occurring at the ends of the selected edges."; advice from forum threads is to adjust the size, deselect some edges (disable Tangent Chain), or split into separate operations; geometry causes include small adjacent faces, sharp corners/curves, chamfer size too tight for an inner radius — [Autodesk forum: Help with Chamfer](https://forums.autodesk.com/t5/fusion-support-forum/help-with-chamfer/m-p/9822616/highlight/true) [search-summary].
- Onshape: errors such as "Fillet produces a self-intersecting surface" and "Radius of fillet on face too large"; forum advice: try a smaller radius ("the value at which it fails will match another fillet or feature size… that can provide a hint"), variable fillet, turn off tangent propagation, "allow edge overflow" options, check near-tangent/near-symmetric geometry — [Onshape forum: fillet complex corner](https://forum.onshape.com/discussion/28885/fillet-complex-corner) and other threads, [search-summary].
- SolidWorks: the failure message "is a generic one, typically helpful only in telling you which feature failed, but not exactly why"; failures are order-dependent (1 mm before 2 mm fillets or vice versa) and large selections may fail; **FilletXpert** "simply iterates the fillets until it finds a solve order that does work"; a "What's Wrong" dialog highlights the failing fillet with a description — [TriMech: Introducing FilletXpert](https://store.trimech.com/blog/introducing-filletxpert-in-solidworks/page/13) and [SolidWorks What's Wrong / FeatureXpert help](https://help.solidworks.com/2014/English/SolidWorks/sldworks/HIDD_NEW_WHATS_WRONG_AUTOFIX.htm), both [search-summary].
- FreeCAD: fillet failure typically surfaces as "BRep_API: command not done"; stated causes: "If the fillet has less space than the radius indicates anywhere, the creation fails", multiple edges meeting at an inward vertex, and fillet-after-fuse issues; advice: do fillets last, or fillet shapes before fusing — [FreeCAD tracker #2110](https://tracker.freecad.org/view.php?id=2110) and related issues, [search-summary].

### Inferences
- A significantly better chamfer message for aicad is possible without OCCT's help: on failure, **retry per edge/contour** (bisect the edge set, or try each edge alone) and name the edges that fail alone (with their length, and the length of adjacent faces/edges vs. d); also report the **max feasible d for each failing edge by binary search** (as `max_fillet` does for fillets; `max_chamfer` does not exist in build123d 0.13.0). Fillet failures can additionally use `FaultyContour` -> `Edge(I, J)`-style contour lookups (`MakeFillet` has `NbContours/Contour/NbEdges/Edge/Length` equivalents) and `StripeStatus` to say "radius probably too large" (StartsolFailure), "twisted surface", etc.
- Cheap pre-checks that map to the common causes tools list: edge length < 2d (or < d for end conditions), adjacent face width < d, edge meets 4+ edges at a vertex (OCCT's own unhandled case), tangent-continuous chains (Tangent Chain / tangent propagation), near-coincident edges. These can be reported as "likely cause" lines next to the failing edge name.
- The messages in Fusion/Onshape/OCCT all share one structure: *what failed (feature/edge) + requested size + likely reason + a suggested size or action*. The aicad message "chamfer d=0.5mm failed" has only the second part.
- A partial result (`HasResult`/`BadShape`) exists for fillets and could be exposed to show where the geometry broke.

### Gaps
- No source found that documents common-cause lists *from the OCCT maintainers*; causes come from forum summaries.
- Could not verify that the OCP python wheel (8.0.1.0) exposes the same MakeFillet failure methods as the master header, nor whether MakeChamfer in that build has any status API.
- SolidWorks, Fusion, Onshape, FreeCAD failure details are search-summary only; no vendor page read directly. Exact current SolidWorks error strings were not found.
- I did not find an OCCT issue stating "MakeChamfer cannot report faulty contours" explicitly; the claim is based on the header listing absence.

---

## 5. Units libraries: powers, sqrt, hypot of lengths

### Takeaway
Mature units libraries treat `length ** 2` as an *area*, `sqrt(area)` as a *length*, and `hypot(length, length)` as a *length* (with auto-conversion of mixed units). Onshape's FeatureScript is the stricter outlier: `sqrt(1 meter)` is not defined, and users strip units by dividing by a unit.

### Cited Findings
- pint: supported NumPy ufuncs include `sqrt`, `square`, `cbrt`, `reciprocal`, `multiply`, `divide`, and `hypot`; example from the docs:
```python
legs1 = [3.0, 4.0] * ureg.meter
legs2 = [400.0, 300.0] * ureg.centimeter
hyps = np.hypot(legs1, legs2)
# Result: [5.0 5.0] meter
```
  with the stated behaviour that before `hypot`, `legs2` "was internally converted to the units of legs1" — [pint NumPy support](https://pint.readthedocs.io/en/stable/user/numpy.html) [fetched-LLM-digest]. pint implements this via `__array_function__` and `__array_ufunc__` — same source.
- pint raises `DimensionalityError: Cannot convert from 'inch / minute' ([length] / [time]) to 'joule' ([length] ** 2 * [mass] / [time] ** 2)` — an error that names both quantities and dimensions — [pint tutorial](https://pint.readthedocs.io/en/stable/getting/tutorial.html) [fetched-LLM-digest]. Unit expressions such as `"meter / second ** 2"` are supported; the tutorial's `density*volume` example yields a compound unit that `to_reduced_units()` simplifies — same source. (The tutorial excerpt did not show `Quantity ** 2` or `sqrt` explicitly; support for `**` is implied by exponent units and the `square` ufunc, but not directly demonstrated in a page I read.)
- unyt: ufunc unit rules in source: `_sqrt_unit(unit)` returns `1, unit**0.5`; `_cbrt_unit` returns `unit ** (1.0 / 3.0)`; `_power_unit(unit, power)` returns `unit**power`; `_square_unit(unit)` returns `unit * unit`; `hypot` uses `_preserve_units` (result keeps the unit of the first operand). Incompatible operands raise `UnitOperationError(ufunc, u0, u1)` — [unyt/array.py source](https://unyt.readthedocs.io/en/stable/_modules/unyt/array.html) [fetched-LLM-digest; the digest's headings were garbled but the code lines are as quoted].
- Onshape FeatureScript: "an operation like sqrt(1 meter) isn't well-defined in Onshape. Instead, if a value has length units, you can use an expression like sqrt(#X / inch) * inch"; length is converted to a unitless value by dividing by the unit (`var lengthInMeters = length / meter`); `ValueWithUnits` is internally a map with a `value` field — [Onshape forum: questions about units / magnitude of value with units](https://forum.onshape.com/discussion/8254/questions-about-units) and [magnitude of value with units](https://forum.onshape.com/discussion/6868/magnitude-of-value-with-units) [search-summary].
- FreeCAD `Quantity`: no content obtained (wiki returned an "Access Denied" page).

### Inferences
- The dimension-tracking behaviour aicad's checks would want is the pint/unyt convention: multiplication adds exponents, `**n` multiplies them, `sqrt`/`cbrt`/rational powers halve/third, `hypot` requires equal dimension and returns that dimension, and mismatches raise an error that names the two dimensions (pint's `DimensionalityError` message format is a good template).
- `Quantity ** 2` being "unsupported in checks" is a gap relative to both pint and unyt, where it is basic; supporting `**` with integer/rational exponents, `sqrt`, and `hypot` would match the well-known libraries. An alternative that avoids exposing a units system to the agent is the Onshape approach: divide by a unit to get a scalar.

### Gaps
- FreeCAD Quantity behaviour for power/sqrt not obtained (blocked).
- pint's `Quantity.__pow__` and `sqrt` semantics (non-integer exponents, offset units like degC) not verified from a page I read.
- Onshape ValueWithUnits `^` / `sqrt` semantics are from forum search summaries, not from the FeatureScript reference.

---

## 6. Report verbosity: summarising many passing checks

### Takeaway
Established test runners print **one line of counts always** ("1 failed, 1 passed, … in 0.12s"), print **detail only for failures/errors by default** (`-r fE`), and let the user widen the summary with an opt-in flag (`-ra` for all except passed, `-rA` for all); linters print one "success" line, and `--quiet` modes suppress even that while still reporting problems.

### Cited Findings
- pytest `-r` characters: `f` failed, `E` error, `s` skipped, `x` xfailed, `X` xpassed, `p` passed, `P` passed with output, `a` all except passed, `A` all, `N` none; "By default, pytest uses `fE`" (failures and errors); the final line always shows counts across all statuses, e.g. `== 1 failed, 1 passed, 1 skipped, 1 xfailed, 1 xpassed, 1 error in 0.12s ===`; failure lines look like `FAILED test_example.py::test_fail - assert 0` (id plus short reason) — [pytest: Managing pytest's output](https://docs.pytest.org/en/stable/how-to/output.html) [fetched-LLM-digest].
- ruff: its `--quiet` flag silences diagnostic and warning logs and messages like "all checks passed" while retaining summary messages that indicate problems, such as the number of diagnostics — [ruff commit "use new command line arguments"](https://git.joshthomas.dev/mirrors/ruff/commit/3862dc26269fe06f811eccb161fd5308676f3511) [search-summary].
- cargo test prints a per-binary summary like `test result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 33 filtered out; finished in 0.00s`; `--quiet` reduces but does not eliminate output — [Rust users forum: cargo test verbose output](https://users.rust-lang.org/t/cargo-tests-verbose-output-can-i-quiet-it/139659) [search-summary]. (mypy's `Success: no issues found in N source files` single line is from my background knowledge only, not verified by a fetched page.)
- CAD checkers: SolidWorks Clearance Verification lists only the clearances that fail the threshold, with the measured value beside each (section 2); Fusion Interference distinguishes three outcomes (none / coincident only / positive volume) (section 2).

### Inferences
- Convention to adopt for build/check output: (1) one summary line with counts by outcome ("34 passed, 1 failed, 2 info"), (2) full detail only for failures (name of the check, measured value, required value, margin), (3) passes are collapsed by default and available through a flag (like `-rA`), (4) a stable, copy-pasteable id for each failing check (`FAILED file::check - reason`), (5) an informational class distinct from pass/fail (pytest's skipped/xfailed; Fusion's coincident-only) so notes don't pollute the pass/fail count. This would cut ~35 lines of build check text to a few lines on the happy path.
- The agent reading the output benefits from the margin ("measured 0.42mm, need >= 0.5mm") on failures, mirroring Clearance Verification's value-beside-each-failure presentation.

### Gaps
- No source found on how LLM agents specifically prefer such output (no agent-specific reporting study located).
- Only pytest's doc was read directly; ruff/cargo claims are search-summary; Jest/Go/unittest conventions not researched.
