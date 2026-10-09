# Comparison

![the options side by side](compare.png)

| option | status | size | mass | parts | checks | lints |
|---|---|---|---|---|---|---|
| tight | ok | 62.4 x 36.4 x 27mm | 61.3169g | 5 | 16/16 | potential-overhang ×1, allowed ×6 |
| skill_3mm | FAILED | 62.4 x 36.4 x 28.2mm | 62.6641g | 5 | 15/16 | potential-overhang ×1, allowed ×6 |

## Options

- tight: `parts/gadget.py -o standoff=1.8mm`
- skill_3mm: `parts/gadget.py -o standoff=3mm`

## Failed checks

- skill_3mm: pilots: pilot wall

## Differences

- size: 62.4 x 36.4 x 27mm (tight) vs 62.4 x 36.4 x 28.2mm (skill_3mm)
- mass: 61.3169g (tight) vs 62.6641g (skill_3mm)
- standoff: 1.8mm (tight) vs 3mm (skill_3mm)
- base.standoff: 1.8mm (tight) vs 3mm (skill_3mm)
- lid.standoff: 1.8mm (tight) vs 3mm (skill_3mm)
