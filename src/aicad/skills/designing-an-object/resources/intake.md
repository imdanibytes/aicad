# Intake: what to ask, and what to assume

Ask the user what only they know; decide the rest from the skills. When no
user is there to ask, assume the conventional answer and mark it `assumed`
in the docstring, so a reader sees which numbers are yours.

| question | why it matters | if nobody answers |
|---|---|---|
| What is it for? | decides which skill's convention applies | the usual use of an object of that name |
| What does it hold or carry, and how heavy? | decides the load, the brace, the fixings and the print orientation | a generous everyday load, stated |
| Where does it go, and on what? (a stud wall, plasterboard, a desk) | decides the fixings | plasterboard with plugs or anchors named; into studs if a shelf |
| How plain or fancy? | decides visible joints and finish | plain and conventional |
| Which sizes are fixed? (the shelf's depth, the board's holes) | these are measured at the end | none beyond what was said |
| How will it be made? (a printer, a table saw, a CNC router, a service) | decides process, material and which joints are possible | the cheapest common process for the object |
| Must it come apart? | decides screws and inserts against glue or snaps | parts a user services come apart; furniture does not |

Write it in the part file's docstring:

```
Intake:
- purpose: hang one coat by its loop, behind a door (given);
- what it carries: up to about 3kg, pulling down on the seat (assumed);
- plain or fancy: plain (given);
- constraints: PETG; two 4mm screws into a timber door (given).
```
