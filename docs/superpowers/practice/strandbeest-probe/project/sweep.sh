#!/bin/zsh
# Sweep the crank through a full turn: one build per angle (aicad has no swept check for a closed linkage),
# every check run at each angle, each foot's centre and its clearance to the floor measured.
# usage: ./sweep.sh parts/strandbeest.py strandbeest 10 "a b"  -> exports/sweep-strandbeest.csv and .log
file=$1; root=$2; step=$3; legs=${4:-a}
out=exports/sweep-$root
hdr="crank_deg"
for l in ${=legs}; do hdr="$hdr,${l}_foot_x_mm,${l}_foot_z_mm,${l}_foot_to_floor_mm"; done
echo "$hdr,failing_lines" > $out.csv
: > $out.log
for ((a=0; a<360; a+=step)); do
  exprs=()
  for l in ${=legs}; do exprs+=("$root.mech.${l}_T2.hole_F.center" "distance($root.mech.${l}_T2, $root.mech.floor)"); done
  res=$(uv run aicad measure $file "${exprs[@]}" --checks -o crank=${a}deg 2>&1)
  echo "== crank $a" >> $out.log; echo "$res" >> $out.log
  row="$a"
  for l in ${=legs}; do
    foot=$(echo "$res" | grep -m1 "${l}_T2.hole_F.center" | sed -E 's/.*= \(([-0-9.]+)mm, ([-0-9.]+)mm, ([-0-9.]+)mm\).*/\1,\3/')
    dist=$(echo "$res" | grep -m1 "^distance($root.mech.${l}_T2" | sed -E 's/.*= ([-0-9.]+)mm.*/\1/')
    row="$row,$foot,$dist"
  done
  fails=$(echo "$res" | grep -c -E "FAIL|error")
  echo "$row,$fails" >> $out.csv
done
echo done
