# V32Racer

A 2.5D banking  hover-racer for the Vircon32 fantasy  console, written in
Lua and  built with `v32lua`. Think  Pole Position / Rad  Racer / F-Zero,
but the road *rolls*: corners are  banked, a few straights corkscrew, and
your craft  banks with it.  Three laps,  seven AI rivals,  eight courses,
boost  pads, course  select, countdown,  results with  best times  on the
memory card, and a pause menu.

## Build

```
    make clean      # clear build byproducts
    make            # build the game
    make debug      # build with debug support
	make stats      # build verbosely
```

Needs  `v32lua`, the  Vircon32 DevelopmentTools  (png2vircon, wav2vircon,
packrom, assemble or  v32as) and `ffmpeg` for the music.  The Makefile is
nostalgick's.

It will build the `V32Racer.v32` CART in `bin/` (and `V32RacerOpt.v32` if
`v32opt` is installed).

## Controls

| | |
|---|---|
| D-pad left/right | steer |
| A | accelerate (and confirm in menus) |
| B | brake (back in menus) |
| L / R | lean onto the left / right shoulder: more grip on a bank, costs speed |
| START | pause menu |
| Y | toggle the CPU/GPU debug readout |

Physics: banked road pulls you toward  its low side and centrifugal force
throws you to  the outside; leaning and steering fight  both. Steep banks
have rails. Boost pads give a speed burst. Rivals rubber-band.

## Performance

The Vircon32  GPU has a  budget of 9 screens  of pixels per  frame; every
draw is charged its whole scaled region size (capped at one screen, x1.15
if scaled, +0.25 if  rotated) *whether or not it is  on screen*, and once
the budget is spent every later  draw that frame is silently dropped. The
CPU has about 250,000 cycles per frame. The first version of the renderer
averaged ~11.5  screens and ~650  draws per frame (unplayable);  this one
averages 3.5-4.3 screens  (worst frame about 6) and  ~310-390 draws, with
about a third of the Lua work. How:

* Far  segments shorter  than a  band are  merged, so  bands are  laid by
  screen pitch (6/8/11  px for high/medium/low) rather  than per segment;
  at most 72/56/42 segments are projected.

* One draw for the rumble strip, one for the asphalt, dashes only on even
  stripes; no per-band ground stripes.

* Nothing is drawn  below the lowest row the rolled  screen can show; the
  sky is sized to what the roll  exposes; the backdrop is a 704 px window
  of the  strip (a  scratch region),  not two 1024  px draws;  props that
  would be off the side of the screen are skipped.

* The quality  governor steps  down when  frames double  or when  the GPU
  budget is nearly spent. The pause menu can also set it by hand.

(The renderer  is approximate  but uses  the real  sprite sheet.)  In the
game, Y toggles the CPU % and GPU screens-used readout.

## Memory (important)

At present  time, `v32lua` has no  garbage collector, and in  the version
this  was  built  with  `print(x,  y, number)`  allocates  a  new  string
on  every  call,  so  a  HUD  that prints  numbers  runs  out  of  memory
after  a  few  minutes.  All  HUD  numbers  are  therefore  printed  from
a  table  of  strings  built  once  (`Hud.num`).  The  one-line  compiler
fix  (src/intrinsics/print.c,   already  applied  upstream   should  call
`__builtin_tostring_scratch_a`). Never build strings  with `..` per frame
in this game.

## Music

`assets/music/track00..08.m4a`  are the  tracks supplied:  00 title/menu,
01-08 courses 1-8. Swap  any file (m4a, mp3, ogg, flac  or wav, same base
name) to change  the slot. The `Makefile` converts with  `ffmpeg` to 44.1
kHz 16-bit stereo WAV.
