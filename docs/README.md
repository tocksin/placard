# Documentation

Date: 2026-11-23

The design documents, grouped by subject.  Drawings sit next to the document that uses them.

## [architecture/](architecture/)

- [CPU.md](architecture/CPU.md): CPU operations, instruction set and memory parts
- [CHIPS.md](architecture/CHIPS.md): every chip, one per line (U numbers used on the schematic)
- [ROM.md](architecture/ROM.md): ROM layout, cartridge loading and boot
- [IO.md](architecture/IO.md): the shared port (SNES pads, SD card, PS/2 keyboard and mouse)
- [EXPANSION.md](architecture/EXPANSION.md): expansion slots and the ROM cartridge slot
- [MEMCARD.md](architecture/MEMCARD.md): the 512K memory expansion card
- [WIFICARD.md](architecture/WIFICARD.md): the WiFi expansion card, its driver and demo (`WIFI.PLC`) and the browser's commands; designed, not built
- [PLD_USAGE.md](architecture/PLD_USAGE.md): unused pins and product terms in each 22V10

## [timing/](timing/)

- [TIMING.md](timing/TIMING.md): every timing path at 25.175 MHz, from the datasheets and on the routed main board
- [PREORDER_TESTS.md](timing/PREORDER_TESTS.md): which tests on the layout, PLD files and datasheets would have caught the rev A faults before the order, and what else they flag
- [ALU_TIMING.md](timing/ALU_TIMING.md), [FETCH_TIMING.md](timing/FETCH_TIMING.md), [VIDEO_TIMING.md](timing/VIDEO_TIMING.md), [WE_TIMING.md](timing/WE_TIMING.md), [XY_TIMING.md](timing/XY_TIMING.md): individual paths

## [video/](video/) and [sound/](sound/)

- [VIDEO.md](video/VIDEO.md): VGA timing, video modes, line repeat, row tint
- [HIRES.md](video/HIRES.md): rev B's 160-read lines (160 x 256 colors, 320 x 16, 640 x 4)
- [COLORS.md](video/COLORS.md): the color decoder PLD
- [SOUND.md](sound/SOUND.md): line-fetched audio, DAC and the sound driver
- [MUSIC.md](sound/MUSIC.md): music player and tracker

## [software/](software/)

- [LIBRARY.md](software/LIBRARY.md): the standard library and jump table
- [BASIC.md](software/BASIC.md): PLACARD BASIC
- [DOS.md](software/DOS.md): the DOS and `.PLC` program files
- [MENU.md](software/MENU.md): the demo menu
- [PINBOARD.md](software/PINBOARD.md): Pinboard, a windowed desktop with a file browser, a clock, a calculator and an editor, in 2, 4 or 16 colors (`PINBOARD.PLC`)
- [PHOTOS.md](software/PHOTOS.md): the photo viewer, its picture editor and the picture files, 160 x 240 in 256 colors on rev B (`PHOTO.PLC`)
- [WAVE.md](software/WAVE.md): the sound player, which plays 8-bit WAV recordings from the SD card (`WAVE.PLC`)
- [WEB.md](software/WEB.md): the web browser for the WiFi card: the module fetches and lays out the page and converts its pictures, the Placard draws (`WEB.PLC`); runs in simulation only
- [TEST.md](software/TEST.md): the system test on the SD card (`TEST.PLC`)
- [SCRAP.md](software/SCRAP.md): SCRAPWRIGHT, a ship salvage game (`SCRAP.PLC`, phase 3)
- [SKYWARD.md](software/SKYWARD.md): Skyward Tobi, a side-scrolling platform game (`SKYWARD.PLC`)
- [LAMPLIGHTER.md](software/LAMPLIGHTER.md): Lamplighter, an exploration platform game in progress (`LAMP.PLC`)
- [EMULATOR.md](software/EMULATOR.md): the web emulator
- [BOING.md](software/BOING.md), [WIRE3D.md](software/WIRE3D.md): demos
- [ROM_SURVEY.md](software/ROM_SURVEY.md): what other machines' ROMs have, and which of their speed tricks ours uses
- [SOFTWARE_ROADMAP.md](software/SOFTWARE_ROADMAP.md): what comes next

## [hardware/](hardware/)

- [SCHEMATIC_PLAN.md](hardware/SCHEMATIC_PLAN.md): schematic rules
- [SCHEMATIC_DRAWING_RULES.md](hardware/SCHEMATIC_DRAWING_RULES.md): how Justin wants schematics drawn, with his requests
- [BRINGUP.md](hardware/BRINGUP.md): build order and a test for each chip
- [PLD_PROGRAMMER.md](hardware/PLD_PROGRAMMER.md): Raspberry Pi and XGecu programmer setup, and the command that programs each PLD
- [PROGRAMMER.md](hardware/PROGRAMMER.md): proposal for a home-built programmer (Arduino Mega, one socket) for the PLDs and the cartridge EEPROM; not built
- [RELEASES.md](hardware/RELEASES.md): board revisions (rev A as ordered, rev B working)
- [J8_ADAPTER.md](hardware/J8_ADAPTER.md): adapter board and printed spacer that put the cartridge connector on a rev A board (design for review)
- [REVB_MOD.md](hardware/REVB_MOD.md): hand modification that makes a rev A board work like rev B (five wires, five bent pins)
- Board pictures, drawn from the board files by `src/scripts/gen_board_pictures.py`: the main board (`placard_board_layout.png`), its copper (`placard_board_routing.png`) and the cartridges (`cart_board_32k.png`, `cart_board_64k.png`); the dimension drawing (`placard_main_dimensions.pdf`) and the shell keepouts (`shell_keepout.png`)

## [case/](case/)

- [CASE.md](case/CASE.md): the case, with its drawings and renders

## [bom/](bom/)

- [BOM.md](bom/BOM.md): index of the bills of materials (one per assembly, `.md` and `.csv`), written by `src/scripts/gen_bom.py`

## Other

- [WORKFLOW.md](WORKFLOW.md): how changes reach `main`
- [logo/](logo/README.md): the logo
- [archive/](archive/README.md): drawings the design has moved on from, kept for reference
