# Manufacturing files

Exports of the main board (`PCB2`) for ordering it, for example from JLCPCB.

| File | Used for |
|---|---|
| Gerber (`.zip`) | Making the bare board |
| BOM (`.xlsx`) | Parts to fit |
| CPL / pick-and-place (`.xlsx`) | Position of each part |

Order options: 2 layers, 1.6 mm thick, 1 oz copper.

R1–R16 are in the CPL file but not in the BOM. This is intended: they are the pads for the Peltier elements, so leave them empty when ordering assembly.
