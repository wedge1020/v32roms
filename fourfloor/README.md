# Four on the Floor

A four-panel dance game for the  Vircon32, written in Lua for v32lua. The
music is V32SYNTH (`--#tone`): every song is a text file of notes, so the
twelve tracks (16 minutes) take about  270 KB of the cartridge. Recorded,
they would take 172 MB.

| | |
|---|---|
| ![Title screen: the logo between the dancer and the alien](screenshots/title.png) | ![Picking a record: Marigold, with its four difficulties](screenshots/select.png) |
| ![Playing Can-Can Kick on HARD, the dancer mid-kick](screenshots/cancan.png) | ![Playing Marigold on HARD, with the alien and its saucer](screenshots/marigold.png) |

    make            # bin/fourfloor.v32

## Playing

| Panel | D-pad | or button |
|---|---|---|
| left | Left | L |
| down | Down | B |
| up | Up | A |
| right | Right | R |

START confirms;  **X** (SELECT on most  mats) opens the options  from the
record crate.  In a song,  START (either  player's) pauses: go  on, start
over, set the music and effect volumes, or go back to the records. Player
2 joins with START on pad 2, with their own difficulty and options.

**Dance mats.** Map the mat's left, down,  up, right to **L, B, A, R** in
the emulator's controls. The console never reports Left with Right, or Up
with Down, so a mat mapped to  the D-pad cannot do those jumps. Options >
PAD TEST shows what  arrives. If a mat can only be a  D-pad, set JUMPS to
D-PAD SAFE:  opposite pairs (and  an arrow opposite  a held one)  move to
another panel.

**Timing.** Windows in  frames either side: FLAWLESS 1,  PERFECT 2, GREAT
5, GOOD 8. If the results screen  shows mostly LATE (a TV or audio buffer
adds  delay), raise  JUDGE TIMING;  mostly EARLY,  lower it.  A held  bar
shrinks into its arrow, and its tip  arrives when the hold ends. It turns
red while  the panel is up;  a hold lives  through 14 frames of  that, so
letting go just before the tip arrives is safe.

Scores and options are kept on the memory  card if there is one and it is
blank or already this game's.

## Adding a song

1. `songs/NAME.tone`: V32SYNTH with `# title:`, `# artist:`, `# key:`, `# genre:` comments, a `song main` that plays through
   and a looping `song preview`. One constant tempo. Channels have roles the chart maker relies on: 1 lead, 2 harmony,
   3 arps, 4 bass, 5 kick, 6 snare, 7 hats, 8 extras. `make check` checks all that and the loudness.
2. A line in `songs/setlist.txt` (name, emblem sprite, palette, and 1 if the alien dances).
3. `make`. With no `songs/NAME.sm`, `tools/autochart.py` writes one from the notes.

Charts  are ordinary  StepMania  `.sm` files  (four dance-single  charts:
Beginner, Easy, Medium,  Hard are the game's EASY to  EXPERT). `make wav`
renders the songs so a chart  editor has something to play. Edited charts
are never  overwritten; `python3 tools/autochart.py --force  NAME` starts
one again. Rolls  (4) become holds; mines, lifts and  BPM changes are not
supported.

## How it is built

* **Integer mode** (`--#int`): frames, pixels and 1/256 fractions are all the game needs.
* **Arena** (`--#gc arena`): a song's charts are unpacked into tables after `arena.mark()` and dropped in one
  `arena.release()` when it ends (`src/heap.lua`). Nothing allocates during a song.
* **The song clock is a frame counter.** The synth steps once per frame of `main()`, and charts round rows to frames the way the
  synth rounds notes, so arrows and sound agree to the frame, and a late frame delays both alike. The pause menu waits without
  stepping the synth, so the music goes on from the sample where it stopped.
* **Two volumes** (`src/sound.lua`): V32SYNTH has one master volume, so after the synth's step the game scales its music channels
  (4 to 11) and effect channels (12 to 15) itself. This is why it has a `main()` and calls `__v32synth_frame` by hand.
* **Dancers** (`src/stage.lua`): 18 drawings each, mirrored for 36, played as eight two-bar routines once the combo reaches 12; below
  that they answer the player's steps.

Measured in v32sim (version 1.0), Overclock on EXPERT, one player, cycles
a frame while playing (a frame has 250,000):

| Build | Mean | Max |
|---|---|---|
| `--#int`, arena, v32opt -O3 (the default) | 27,882 | 56,230 |
| the same with `--gc marksweep` | 27,881 | 56,242 |
| the same without v32opt | 31,331 | 62,709 |
| `--float`, arena, v32opt -O3 | 31,643 | 60,329 |

Version 1.2 with two players: mean 39,063, max 47,065.

The two heap  modes tie because a song allocates  nothing while it plays;
the arena is the  choice because its release costs the  same at any size,
its blocks  have no  headers, and  no collection can  ever land  inside a
song.  Unpacking two  EXPERT  charts takes  up to  8  frames, before  the
lead-in starts.  The GPU  draws about  1.4 of its  2.07 million  pixels a
frame with two players.

In the  cartridge, 6  MB is  the two sprite  sheets (textures  are stored
uncompressed), 97 KB the 48 charts.

| File | |
|---|---|
| `fourfloor.lua` | hints, screens, main loop |
| `src/play.lua` | clock, chart unpacking, judging, note fields |
| `src/pause.lua`, `src/sound.lua` | the pause menu; volumes and the synth's step |
| `src/menus.lua`, `src/results.lua`, `src/stage.lua` | the other screens; the club and the dancer |
| `src/input.lua`, `src/save.lua`, `src/heap.lua`, `src/gfx.lua` | pads, memory card, arena, sprites and text |
| `src/songs.lua`, `src/regions.lua` | generated (`tools/mkcharts.py`, `tools/make_art.py`) |
| `songs/` | `.tone` music, `.sm` charts, `setlist.txt`, `ui.tone` (menu sounds) |

The songs credited to V32SYNTH  are original; the others are arrangements
of public-domain pieces.

