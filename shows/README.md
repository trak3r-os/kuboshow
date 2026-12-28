# Shows

Complete shows made for one wall (a Raspberry Pi 4, one 800 × 600 projector) and the scripts that build, install and check them. They are examples of what the desk can do and a starting point for your own.

| Folder | Shows | What it is |
|---|---|---|
| [`christmas-megademo`](christmas-megademo) | Christmas Megademo · Event DJ Set · Event Super DJ Set · Event Speaker · Event Kids Show · Event Facade | Shows for events, 8 to 12 scenes each, launched by hand or with Auto-cycle. `kit.py` is a small vocabulary for writing scenes in Python |
| [`super-demo`](super-demo) | Super Demo | A full-screen demo of 16 scenes in 3 min 4 s at 125 bpm. Load it and press **Play** |
| [`tech-demo`](tech-demo) | Under the Hood | 57 scenes that explain how the shaders and the desk work, with captions, in 6 min 46 s |
| [`amiga-arcade`](amiga-arcade) | Amiga Arcade · Amiga Arcade Recorded | The frames, titles and shaders around the picture of an Amiga that plays games and demos |
| [`amiga-attract`](amiga-attract) | | The program that makes a real Amiga run a list for hours and ask the desk for the scene of each item |
| [`amiga-live`](amiga-live) | Amiga Live | The same list, with the audience: phones write on the Amiga's screen and vote for what it plays next |

The texts of Speaker and Kids Show are in Spanish, for the audience they were made for. To change a text, launch the scene on the desk, edit the text and press **Update from screen** in the menu of that scene; or edit `events.py` and build again.

**Flashing light.** Two scenes use the Strobe effect, at a fixed 2.5 flashes per second: "The Drop" in Event Super DJ Set and "Safe strobe" in Under the Hood, whose "White flash" also brightens the picture with a slow wave. The games and demos of the Amiga are other people's work and have not been checked for flashes.

## Setting up

The scripts run on your computer and reach the Pi (and the Amiga) over SSH.

```bash
cp shows/rig.env.example shows/rig.env      # then write your addresses and keys in it; it stays out of git
```

Each show has a script that makes its JSON file (`build.py`, `tech.py`, `christmas.py`, `events.py`) and another that uploads it (`deploy.sh`, or `assets.sh` and `try.sh`). The pictures and shaders go with it.

**What is not in git:** the video loops, because of their size (`nav_*.mp4` and `amiga_*.mp4`, 123 MB, made from DemoConfig effects) and because some are recordings of commercial games (`amiga-arcade/clips`). Without them, the scenes that use a clip say which file is missing; Amiga Arcade works with the live picture and needs none, but its "Monitor Wall" scene does.

## A real Amiga on the wall

![Amiga Live: a message from a phone in giant letters, the same in a Shell window, two screens at once with the copper, and the page of the guests](../docs/img/amiga-live.jpg)

The Amiga (here a Raspberry Pi 3 that emulates an A4000) goes into the Pi 4 through a USB capture stick and becomes the video `captura0`. It leads the show: before each game or demo it asks the desk for the scene with that name.

What it needs:

- An Amiga with a network, an SSH server and its picture in a capture device ([how to plug it in](../live/CAPTURA.md)).
- The games installed with WHDLoad and the demos of the lists, which are not included. The lists (`arcade.list`, `jukebox.list`) say where each one is expected.
- To build the programs, a cross compiler `m68k-amigaos-gcc`, `vasmm68k_mot`, and `nativo`, a small program that opens and closes an empty PAL screen. Then `amiga-attract/build.sh` and `amiga-live/build.sh`.

```bash
shows/amiga-arcade/deploy.sh                # once: the show "Amiga Arcade" on the Pi (Amiga Live is made from it)
shows/amiga-attract/arcade.sh start         # the list, for ever; "stop" ends it after the current program
shows/amiga-live/live.sh start              # or the list with the audience; prints the pages and the PIN of the host
```

Only one of the two lists can run at a time. Everything goes to the Amiga's memory: nothing is written to its disk, and a power cut removes it, so the list has to be started again from your computer.

### Amiga Live

- **Guests** open `http://GUESTS:8091/` on the same Wi-Fi. They write up to 80 characters, which the Amiga shows as a giant scroller or typed in a Shell window, and vote for the next program. One vote per phone and round, one message every 20 s.
- **The host** opens the address with the PIN that `live.sh` prints: approve or reject messages, show one again, skip it, choose the next program, close the wall. Nothing is shown without approval unless **Show without asking** is on.
- Messages stay in the memory of the Pi. No names or addresses are written to disk. A list of forbidden words (`badwords.txt`) is refused at once.
- The page is plain HTTP for a private network. Do not open it to the internet.

### If a program misbehaves

A demo that never ends makes the Amiga restart (`WATCHDOG`), and so does one that crashes it (`ALERTREBOOT`); after a restart the list has to be started again. One that leaves a screen open is not run again, and the list goes on; it stops only after three of those. `arcade.sh status` and `live.sh status` print the log: `END` is a normal end, `BLANK` means that the empty screen had to be closed by its address because the demo had written over its name, and `HELD` that something was left open.

## Tested

On the Pi 4 at 800 × 600, with the Amiga on a Raspberry Pi 3 and an MS2109 capture stick:

- Amiga Live ran for 10 h 45 min on its first night, 605 programs, and stopped when a demo wrote over the name of its screen. That is corrected and was reproduced and tested on the same machine. The next run stopped after about an hour with the same demo on (Concrete), and the cause was not found, so that demo is off the list. A second whole night is still to be done.
- The wall held 33 fps on average in every hour of that night, the Amiga's own messages run at 50. A message is on the wall 2 to 4 s after it is approved.
- Super Demo runs at 27 to 31 fps. Christmas Megademo runs at 16 to 20 fps in most of its scenes, below the 25 fps target.
- Guests were simulated, up to 30 at once; it has not been used with a real audience yet.
