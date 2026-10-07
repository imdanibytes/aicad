# Comparison

![the options side by side](compare.png)

| option | status | size | mass | parts | checks | lints |
|---|---|---|---|---|---|---|
| gearbox | ok | 58.5453 x 58.5453 x 23mm | 22.5447g | 7 | 32/32 | none |
| B_4.71 | FAILED | 59.6623 x 59.6623 x 23mm | 23.218g | 7 | 31/32 | none |
| C_4.29 | FAILED | 53.919 x 53.919 x 23mm | 19.5193g | 7 | 31/32 | none |

## Options

- gearbox: `parts/gearbox.py`
- B_4.71: `options/gearbox_opt1.py`
- C_4.29: `options/gearbox_opt2.py`

## Failed checks

- B_4.71: planetary sun: top land
- C_4.29: planetary sun: top land

## Differences

- size: 58.5453 x 58.5453 x 23mm (gearbox) vs 59.6623 x 59.6623 x 23mm (B_4.71) vs 53.919 x 53.919 x 23mm (C_4.29)
- mass: 22.5447g (gearbox) vs 23.218g (B_4.71) vs 19.5193g (C_4.29)
- sun.spec: teeth 15  module 1mm  pressure_angle 20deg  shift 0.122667  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (gearbox) vs teeth 14  module 1mm  pressure_angle 20deg  shift 0.181156  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (B_4.71, C_4.29)
- planets[0].spec: teeth 18  module 1mm  pressure_angle 20deg  shift 0  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (gearbox) vs teeth 19  module 1mm  pressure_angle 20deg  shift 0  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (B_4.71) vs teeth 16  module 1mm  pressure_angle 20deg  shift 0.0641778  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (C_4.29)
- planets[1].spec: teeth 18  module 1mm  pressure_angle 20deg  shift 0  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (gearbox) vs teeth 19  module 1mm  pressure_angle 20deg  shift 0  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (B_4.71) vs teeth 16  module 1mm  pressure_angle 20deg  shift 0.0641778  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (C_4.29)
- planets[2].spec: teeth 18  module 1mm  pressure_angle 20deg  shift 0  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (gearbox) vs teeth 19  module 1mm  pressure_angle 20deg  shift 0  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (B_4.71) vs teeth 16  module 1mm  pressure_angle 20deg  shift 0.0641778  backlash 0.15mm  backlash_from project  internal false  addendum 1  dedendum 1.25  root_fillet 0.38mm (C_4.29)
- ring.spec: teeth 51  module 1mm  pressure_angle 20deg  shift 0.122667  backlash 0.15mm  backlash_from project  internal true  addendum 0.91  dedendum 1.25  root_fillet 0.38mm (gearbox) vs teeth 52  module 1mm  pressure_angle 20deg  shift 0.181156  backlash 0.15mm  backlash_from project  internal true  addendum 0.98  dedendum 1.25  root_fillet 0.38mm (B_4.71) vs teeth 46  module 1mm  pressure_angle 20deg  shift 0.309511  backlash 0.15mm  backlash_from project  internal true  addendum 0.93  dedendum 1.25  root_fillet 0.38mm (C_4.29)
