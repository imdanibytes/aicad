"""A grown body laid out, drawn, built and checked (grown bodies spec).

- The numerics (numpy, scipy, shapely; no OCP): `layout` lays out the least-weight members of a brief (`symmetry` its
  mirrors), `form`, `forms_even`, `biarc` and `draft_outline` draw them in a form language, `plane_fe`, `even` and
  `flange` solve and even a section in plane stress, `check_plane` reads one for `grown_ok`.
- `apply` solves a `Grow` and builds its drafted solid (`draft`); `check` reads the built body back (`grown_ok`)."""
