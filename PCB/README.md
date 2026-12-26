# Peltier driver PCB

| Top: electronics | Bottom: Peltier elements |
|:---:|:---:|
| <img src="../images/board-top.jpg" alt="3D render of the top of a board, with the driver chips, connectors and power terminals" width="400"> | <img src="../images/board-bottom.jpg" alt="3D render of the bottom of a board, with 16 Peltier elements in two rows" width="400"> |

A 16-channel driver board for TEC1-04902 K16 Peltier elements. Each channel has its own H-bridge, so it can be switched off or driven in either direction (heat or cool). Boards chain together, and the whole chain is controlled over four logic signals.

| | |
|---|---|
| Channels | 16 (2 rows of 8) |
| Driver | DRV8837, one per channel |
| Load | TEC1-04902 K16 Peltier element, one per channel |
| Load supply (VDD) | 1.7 V maximum |
| Control | 4 × 74HC595 shift registers, 32 bits per board |
| Board | 221 × 50.7 mm, 2 layers, 1.6 mm FR4, 1 oz copper |
| Design tool | EasyEDA Pro 4.1 |

## Schematic

Click a page to open it full size.

| Main board | 4-channel driver block (used four times) |
|:---:|:---:|
| <a href="schematic/main.svg"><img src="schematic/main.svg" alt="Schematic of the main board: four driver blocks, buffers and connectors" width="400"></a> | <a href="schematic/driver-block.svg"><img src="schematic/driver-block.svg" alt="Schematic of the driver block: one shift register and four H-bridges" width="400"></a> |

## Files

Open [`PeltierBlocks/PeltierBlocks.eprj3`](PeltierBlocks/PeltierBlocks.eprj3) in EasyEDA Pro. Keep the folder structure intact, because the project loads the other files from it.

| Path | Contents |
|---|---|
| [`sch/Schematic2/`](PeltierBlocks/sch/Schematic2/) | Main schematic: four driver blocks, buffers and connectors |
| [`sch/BLK-DRV8837/`](PeltierBlocks/sch/BLK-DRV8837/) | Reusable 4-channel block: one 74HC595 and four DRV8837s |
| [`pcb/PCB2.epcb2`](PeltierBlocks/pcb/PCB2.epcb2) | **Main 16-channel board. This is the one to manufacture.** |
| [`pcb/BLK-DRV8837.epcb2`](PeltierBlocks/pcb/BLK-DRV8837.epcb2) | Layout of the 4-channel block |
| [`panel/Panel1.epan2`](PeltierBlocks/panel/Panel1.epan2) | Empty panel, unused |

The Gerber, BOM and CPL (pick-and-place) files for ordering are in [`manufacturing/`](manufacturing/). If you change the design, export them again from `PCB2`.

## Power

There are two supplies with a common ground:

| Rail | Terminal | Powers |
|---|---|---|
| VCC | P1 | Logic: shift registers, buffers and the logic side of the drivers |
| VDD | P2 | Loads, through the DRV8837 motor supply (VM) |

Polarity is marked `+` and `-` on the silkscreen.

- **VCC:** use 5 V with a 5 V Arduino, and do not exceed 5.5 V. A 3.3 V controller needs VCC at 3.3 V or a level shifter.
- **VDD: 1.7 V maximum.** The full display (four boards, 64 Peltier elements) was tested at 10.36 A, with the bench supply at its current limit. It can draw more from a stronger supply, so use one with an adjustable current limit and set it to about 10.4 A. Use short, thick wires, because even a small voltage drop matters at 1.7 V.
- **Chained boards:** load current adds up quickly. Feed VDD and GND to each board through P2 rather than running the whole chain through the pin headers.
- **Capacitors:** the board only has 100 nF decoupling capacitors, so add bulk capacitance at the VDD supply.

## Connectors

The male headers along the top edge are inputs. The female headers along the bottom edge pass the same signals to the next board.

| Pin | Logic: U22 (in) / U23 (out) | Load power: U25 (in) / U26 (out) |
|---|---|---|
| 1 | D-In (U22) / D-Out (U23) | GND |
| 2 | Latch | GND |
| 3 | CLK | GND |
| 4 | nSleep | GND |
| 5 | VCC | VDD |
| 6 | VCC | VDD |
| 7 | VCC | VDD |
| 8 | GND | VDD |

H1–H4 are 6-pin headers, one per block, for probing or debugging. Their pinout is VCC, DOUT, DIN, Latch, CLK, nSleep.

## Mounting the Peltier elements

The Peltier elements connect to the R1–R16 pads on the bottom of the board. The schematic shows them as 330 Ω resistors, but that is only a placeholder. They are excluded from the BOM and should not be fitted during assembly.

1. Hold the board with the bottom side facing you and the male input headers at the top.
2. Stick each element down with thermal tape, with the printed side facing you and the wires pointing down.
3. Solder the red wire to the right pad (pad 1) and the black wire to the left pad (pad 2).

If a pixel heats when it should cool, swap its two wires.

## Control

Data passes through the registers in this order:

```
D-In → U1 (R1–R4) → U6 (R5–R8) → U11 (R9–R12) → U16 (R13–R16) → D-Out
```

The first byte sent ends up in the last register, so send the byte for U16 first and the byte for U1 last. With chained boards, start with the board furthest from the controller.

Each channel uses two bits. With `shiftOut(..., MSBFIRST, ...)`, each byte maps as follows:

| Bits | 7, 6 | 5, 4 | 3, 2 | 1, 0 |
|---|---|---|---|---|
| **Signal** | IN2, IN1 | IN2, IN1 | IN2, IN1 | IN2, IN1 |
| **U1** | R1 | R2 | R3 | R4 |
| **U6** | R5 | R6 | R7 | R8 |
| **U11** | R9 | R10 | R11 | R12 |
| **U16** | R13 | R14 | R15 | R16 |

| IN2 | IN1 | Output |
|---|---|---|
| 0 | 0 | Off |
| 0 | 1 | Forward: pad 1 positive, pad 2 negative |
| 1 | 0 | Reverse: pad 1 negative, pad 2 positive |
| 1 | 1 | Brake: both pads low |

Which direction heats depends on how the Peltier is wired.

> [!IMPORTANT]
> The shift registers power up in a random state and their outputs are always enabled. Hold **nSleep low** at startup, shift in all zeros, pulse Latch, and only then set nSleep high.

## Bill of materials

Quantities are for one board.

| Qty | Part | Designators | LCSC |
|---:|---|---|---|
| 16 | DRV8837DSGR-JSM H-bridge | U2–U5, U7–U10, U12–U15, U17–U20 | C22447132 |
| 4 | 74HC595 shift register, SOP-16 | U1, U6, U11, U16 | C18164493 |
| 2 | SN74LVC2G34DBVR buffer (CLK and Latch) | U21, U24 | C347589 |
| 38 | 100 nF capacitor, 0805 | C1–C38 | C49678 |
| 2 | Screw terminal, 2-pin, 5 mm | P1, P2 | C8269 |
| 2 | Right-angle male header, 1×8, 2.54 mm | U22, U25 | C32713267 |
| 2 | Right-angle female header, 1×8, 2.54 mm | U23, U26 | C2897390 |
| 4 | Male header, 1×6, 2.54 mm | H1–H4 | C37208 |
