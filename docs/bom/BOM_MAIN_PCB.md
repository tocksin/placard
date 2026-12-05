# Bill of materials: main board assembly PLC-2001

Date: 2026-12-04

The main board, built: the bare PCB, every part on the schematic, and the sockets, jumper shunts that are not drawn.  It is one line of the case assembly.

63 lines, 186 parts on the schematic.  Cost: **$219.02** for one assembly at these quantities, **$207.50** without the optional parts (expansion slot sockets J9-J12).  31 lines are estimates (*est.*).  Written by `src/scripts/gen_bom.py`; the same list is in [BOM_MAIN_PCB.csv](BOM_MAIN_PCB.csv).  The other BOMs are listed in [BOM.md](BOM.md).

| Qty | References | Part number | Manufacturer | Description | Value | Unit $ | Total $ | Price from | Notes |
|--:|---|---|---|---|---|--:|--:|---|---|
| 1 |  | PLC-1001 rev B | (custom PCB) | PCB, main board, 290 x 215 mm, 4-layer, 1.6 mm, HASL lead-free |  | 16.00 | 16.00 | est.: JLCPCB/PCBWay typical | Not on the schematic. |
| 1 |  | 507302B00000G | Boyd | Heat sink, TO-220, vertical, bolt-on, 24 C/W (on U43) |  | 0.37 | 0.37 | est.: Mouser, 2026-12-04 | Not on the schematic.  U43's tab is GND, so no insulator |
| 1 |  |  |  | M3 x 8 pan head screw and M3 nut (heat sink to U43) |  | 0.10 | 0.10 | est.: any M3 x 8 machine screw and nut | Not on the schematic. |
| 20 | U1-U17, U35, U38, U42 | ATF22V10C-7PX | Microchip | PLD, 22V10, 7.5 ns, PDIP-24 0.3" (programmed) |  | 2.99 | 59.80 | Mouser | State U1; Branch U2; PC U3, U4; ALU U5, U6; Address mux U7-U10; Memory control U11; I/O decode U12; H counter U13; V counter U14; Sync U15; Color decoder U16; Instruction register U17; Audio slot U35; Shared port U38; PS/2 receiver U42 |
| 5 | U18-U22 | SN74F377AN | Texas Instruments | Octal D flip-flop with enable, 74F, DIP-20 |  | 1.54 | 7.70 | Mouser |  |
| 1 | U23 | CD74HCT377E | Texas Instruments | Octal D flip-flop with enable, 74HCT, DIP-20 (line code: drives the row tint) |  | 1.29 | 1.29 | Mouser |  |
| 1 | U25 | CD74ACT273E | Texas Instruments | Octal D flip-flop with clear, 74ACT, DIP-20 |  | 2.45 | 2.45 | Mouser |  |
| 3 | U26, U27, U29 | SN74F541N | Texas Instruments | Octal buffer, 3-state, 74F, DIP-20 |  | 1.49 | 4.47 | Mouser |  |
| 2 | U31, U32 | AS7C256C-15PCN | Alliance Memory | SRAM, 32K x 8, 15 ns, PDIP-28 0.3" |  | 15.21 | 30.42 | Mouser |  |
| 1 | U36 | SN74HCT574N | Texas Instruments | Octal D flip-flop, 3-state, 74HCT, DIP-20 |  | 1.46 | 1.46 | Mouser |  |
| 1 | U40 | MCP1700-3302E/TO | Microchip | 3.3 V LDO regulator, 250 mA, TO-92 |  | 0.50 | 0.50 | Mouser |  |
| 1 | U43 | LM2678T-5.0/NOPB | Texas Instruments | Step-down regulator, 5 V 5 A, 260 kHz, 8-40 V in, TO-220-7 with staggered leads |  | 8.32 | 8.32 | Mouser: 2026-12-04, only 11 in stock | The 5 V supply, from the 12 V input; bolt its heat sink on before soldering |
| 1 | X1 | ECS-100A-251.7 | ECS Inc. | Clock oscillator, 25.175 MHz, 5 V, full-size DIP-14 can | 25.175 MHz | 4.06 | 4.06 | Digi-Key: Mouser has no stock (Justin, 2026-10-22) |  |
| 2 | J2, J3 |  |  | SNES controller socket, 7 pin | SNES pad | 4.00 | 8.00 | est.: ZedLabz right-angle SNES port (Amazon/eBay) |  |
| 1 | J4 | DM1AA-SF-PEJ(82) | Hirose | SD card socket | SD (SPI) | 4.56 | 4.56 | Mouser: SMD, push-push (no horizontal through-hole SD socket exists) |  |
| 1 | J5 | KMDGX-6S/6S-S4N | Kycon | Stacked dual mini-DIN-6 receptacle (PS/2), right angle, shielded: mouse top, keyboard bottom | PS/2 kbd + mouse | 3.72 | 3.72 | Mouser |  |
| 1 | J6 | 54-00174 | Tensility | 3.5 mm audio line out jack, 4 pole (TRRS), right angle, TH (a TRS plug's sleeve spans R2 and S) | 3.5 mm | 0.73 | 0.73 | Digi-Key: Justin, 2026-10-22 |  |
| 1 | J7 | A-HDF 15 A-KG/T | Assmann WSW | DE-15 high-density receptacle (VGA), with mounting holes | VGA | 1.36 | 1.36 | Digi-Key: Justin, 2026-10-22 |  |
| 1 | J8 | 87715-9106 | Molex | Cartridge slot: card edge, 64 contacts, 1.0 mm, keyed (PCIe x4 style), vertical TH |  | 2.88 | 2.88 | Mouser |  |
| 4 | J9-J12 | 87715-9106 | Molex | Expansion slot: card edge, 64 contacts, 1.0 mm, keyed (PCIe x4 style), vertical TH, as the cartridge slot |  | 2.88 | 11.52 | Mouser | Optional (Justin, 2026-10-22): fit only the slots a card will go in; the computer runs with none.  The same connector as the cartridge slot (EXPANSION.md) |
| 1 | J13 | PJ-102AH | Same Sky | DC barrel jack, 2.0 mm center pin, 5.5 mm sleeve, 5 A, right angle, through hole (12 V in, center positive) |  | 0.83 | 0.83 | Mouser: 2026-12-04 |  |
| 1 | SW1 | ANT11TFHQE | CIT Relay and Switch | Power on/off: SPDT on-on toggle, 5 A 28 V DC, right-angle PCB, 1/4-40 bushing |  | 4.50 | 4.50 | est.: Digi-Key; Mouser has no stock |  |
| 1 | SW2 | TL2285OA | E-Switch | Reset button: push button, two poles (DPDT), momentary, vertical, through hole, 0.1 A 30 V |  | 1.13 | 1.13 | Mouser: 2026-12-04 | Only contacts 2-3 and 4-5 are used: one pole stops the regulator, the other drains +5V through R64 |
| 1 | F1 | MF-RG300-0 | Bourns | Polyfuse, 3 A hold, radial | 3 A hold | 0.73 | 0.73 | Mouser | Part number from the footprint (Fuse_Bourns_MF-RG300) |
| 10 | D1-D6, D9-D11, D19 | 1N5817-TP | Micro Commercial Co | Schottky diode, 1 A, DO-41 (black) | 1N5817 | 0.15 | 1.50 | est.: MCC 1N5817-TP | Black DO-41 Schottky, so it is not mixed up with the glass 1N4148s; any 1N5817 (MCC, onsemi, Diodes Inc.) |
| 1 | D7 | SA15A | Littelfuse | TVS diode, 15 V stand-off, 500 W, DO-15 axial (across the 12 V input, after the fuse) |  | 0.57 | 0.57 | Mouser: 2026-12-04 |  |
| 2 | D8, D20 | SB540-E3/54 | Vishay | Schottky diode, 5 A 40 V, DO-201AD axial | SB540 | 1.33 | 2.66 | Mouser: 2026-12-04 | D8 in series with the input (a reversed plug does nothing), D20 the regulator's catch diode |
| 6 | D12-D17 | 1N4148-TAP | Vishay | Small-signal diode, DO-35 (glass) | 1N4148 | 0.26 | 1.56 | Mouser: Vishay 1N4148-TAP | Any 1N4148 (Vishay, onsemi, Diodes Inc.) |
| 1 | D18 | WP7113ID | Kingbright | Power LED, 5 mm, red diffused, through hole (on +5V) |  | 0.21 | 0.21 | Mouser | D18 with R59 (1k, about 3 mA); any 5 mm LED fits, pick the color |
| 10 | R3, R4, R13, R39-R41, R48, R63, R65, R66 | MFR-25FBF52-10K | Yageo | Resistor, metal film 1%, 1/4 W, axial | 10k | 0.04 | 0.40 | est.: Yageo MFR-25FBF52 series |  |
| 10 | R5-R12, R61, R62 | MFR-25FBF52-47R | Yageo | Resistor, metal film 1%, 1/4 W, axial | 47 | 0.04 | 0.40 | est.: Yageo MFR-25FBF52 series |  |
| 5 | R14, R17, R45-R47 | MFR-25FBF52-3K3 | Yageo | Resistor, metal film 1%, 1/4 W, axial | 3.3k | 0.10 | 0.50 | est.: Yageo MFR-25FBF52 series |  |
| 2 | R15, R18 | MFR-25FBF52-1K6 | Yageo | Resistor, metal film 1%, 1/4 W, axial | 1.6k | 0.10 | 0.20 | est.: Yageo MFR-25FBF52 series |  |
| 2 | R16, R19 | MFR-25FBF52-820R | Yageo | Resistor, metal film 1%, 1/4 W, axial | 820 | 0.10 | 0.20 | est.: Yageo MFR-25FBF52 series |  |
| 1 | R20 | MFR-25FBF52-1K43 | Yageo | Resistor, metal film 1%, 1/4 W, axial | 1.43k | 0.10 | 0.10 | est.: Yageo MFR-25FBF52 series |  |
| 1 | R21 | MFR-25FBF52-715R | Yageo | Resistor, metal film 1%, 1/4 W, axial | 715 | 0.10 | 0.10 | est.: Yageo MFR-25FBF52 series |  |
| 1 | R22 | MFR-25FBF52-2R2 | Yageo | Resistor, metal film 1%, 1/4 W, axial | 2.2 | 0.10 | 0.10 | est.: Yageo MFR-25FBF52 series |  |
| 9 | R23-R31 | MFR-25FBF52-2K | Yageo | Resistor, metal film 1%, 1/4 W, axial | 2k | 0.10 | 0.90 | est.: Yageo MFR-25FBF52 series |  |
| 8 | R32-R38, R59 | MFR-25FBF52-1K | Yageo | Resistor, metal film 1%, 1/4 W, axial | 1k | 0.10 | 0.80 | est.: Yageo MFR-25FBF52 series |  |
| 3 | R42-R44 | MFR-25FBF52-1K8 | Yageo | Resistor, metal film 1%, 1/4 W, axial | 1.8k | 0.10 | 0.30 | est.: Yageo MFR-25FBF52 series |  |
| 3 | R49, R50, R55 | MFR-25FBF52-4K7 | Yageo | Resistor, metal film 1%, 1/4 W, axial | 4.7k | 0.10 | 0.30 | est.: Yageo MFR-25FBF52 series |  |
| 3 | R56-R58 | MFR-25FBF52-910R | Yageo | Resistor, metal film 1%, 1/4 W, axial | 910 | 0.10 | 0.30 | est.: Yageo MFR-25FBF52 series |  |
| 1 | R60 | MFR-25FBF52-22K | Yageo | Resistor, metal film 1%, 1/4 W, axial | 22k | 0.10 | 0.10 | est.: Yageo MFR-25FBF52 series |  |
| 1 | R64 | MFR-25FBF52-68R | Yageo | Resistor, metal film 1%, 1/4 W, axial | 68 | 0.10 | 0.10 | est.: Yageo MFR-25FBF52 series |  |
| 1 | RN1 | 4609X-101-103LF | Bourns | Resistor network, 8 bussed, SIP-9 | 10k | 0.39 | 0.39 | Mouser: Bourns 4609X-101-103LF |  |
| 34 | C1-C23, C25-C27, C29, C31, C32, C35, C36, C38, C42, C43 | FG28X7R1H104KNT00 | TDK | Ceramic capacitor, 5 mm pitch | 100n | 0.10 | 3.40 | Mouser: TDK FG28X7R1H104KNT00 (KEMET C320C104K5R5TA is $0.66 at Mouser) |  |
| 3 | C40, C47, C53 | C330C105K5R5TA | KEMET | Ceramic capacitor, 5 mm pitch | 1u | 0.57 | 1.71 | Mouser: KEMET C330C105K5R5TA |  |
| 4 | C41, C48, C51, C52 | EEU-FR1E471 | Panasonic | Electrolytic capacitor, radial 10.0 mm, 5.00 mm pitch | 470u | 0.97 | 3.88 | Mouser: 2026-12-04 | Low-impedance type, 25 V: the regulator's ripple current runs through these, so no general-purpose part |
| 1 | C44 | 25YXJ220M6.3X11 | Rubycon | Electrolytic capacitor, radial 6.3 mm, 2.50 mm pitch | 220u | 0.35 | 0.35 | est.: Rubycon YXJ series (Digi-Key; Panasonic EEU-FR1C221 out of stock) |  |
| 1 | C45 | FG24C0G1H153JNT06 | TDK | Ceramic capacitor, 5 mm pitch | 15n C0G | 0.58 | 0.58 | Mouser: TDK FG24C0G1H153JNT06 (KEMET C320C153K1G5TA non-stocked) |  |
| 1 | C46 | FG22X7R1E226MRT06 | TDK | Ceramic capacitor, 5 mm pitch | 22u | 1.73 | 1.73 | Mouser: TDK FG22X7R1E226MRT06, 25 V X7R (FG24X5R1A226MRT06 does not exist, FG24X5R1E226MRT06 is obsolete) |  |
| 1 | C49 | FG28X7R1H474KRT06 | TDK | Ceramic capacitor, 5 mm pitch | 470n | 0.36 | 0.36 | Mouser: 2026-12-04 |  |
| 1 | C50 | FG28X7R1H103KNT06 | TDK | Ceramic capacitor, 5 mm pitch | 10n | 0.23 | 0.23 | Mouser: 2026-12-04 |  |
| 2 | JP1, JP2 | PREC002SAAN-RC | Sullins | Pin header, 1 x 2, 2.54 mm (bring-up jumper) |  | 0.15 | 0.30 | est.: Sullins PREC002SAAN-RC |  |
| 1 | L1 | 2100LL-220-H-RC | Bourns | Inductor, 22 uH, 7.5 A, 12 mohm, horizontal toroid, through hole | 22u | 3.24 | 3.24 | Mouser: 2026-12-04 | The regulator's output inductor |
| 2 | TP1, TP2 | 5011 | Keystone Electronics | Test point, multipurpose loop, through hole (bring-up test lead clip point) | GND | 0.45 | 0.90 | est.: Digi-Key (Keystone 5011, black) |  |
| 1 | TP3 | 5010 | Keystone Electronics | Test point, multipurpose loop, through hole (bring-up test lead clip point) | +5V | 0.45 | 0.45 | est.: Digi-Key (Keystone 5010, red) |  |
| 1 | TP4 | 5012 | Keystone Electronics | Test point, multipurpose loop, through hole (bring-up test lead clip point) | 10k to GND | 0.45 | 0.45 | est.: Digi-Key (Keystone 5012, white) |  |
| 1 | TP5 | 5014 | Keystone Electronics | Test point, multipurpose loop, through hole (bring-up test lead clip point) | 10k to +5V | 0.45 | 0.45 | est.: Digi-Key (Keystone 5014, yellow) |  |
| 11 | U18-U23, U25-U27, U29, U36 | ED20DT | On Shore | IC socket, DIP-20 0.3" |  | 0.30 | 3.30 | est.: On Shore ED20DT | Not on the schematic. |
| 20 | U1-U17, U35, U38, U42 | ED241DT | On Shore | IC socket, DIP-24 0.3" |  | 0.40 | 8.00 | est.: On Shore ED241DT | Not on the schematic. |
| 2 | U31, U32 | ED281DT | On Shore | IC socket, DIP-28 0.3" |  | 0.45 | 0.90 | est.: On Shore ED281DT | Not on the schematic. |
| 2 | JP1, JP2 | QPC02SXGN-RC | Sullins | Jumper shunt, 2.54 mm |  | 0.10 | 0.20 | est.: Sullins QPC02SXGN-RC | Not on the schematic.  Bring-up jumpers |
