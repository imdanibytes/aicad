"""Grown bodies' numerics (grown bodies spec): `layout` lays out the least-weight members of a brief, `form` and
`forms_even` draw them in a form language, `plane_fe`, `even` and `flange` solve and even a section in plane stress,
`check_plane` reads one for `grown_ok`. Pure numerics (numpy, scipy, shapely): never imports OCP or `aicad.kernel`;
the solid and the check are `aicad.kernel.grow`'s, the plain data `aicad.core.grow_types`."""
