--#title "Four on the Floor"
--#version "1.2"
--#int
--#gc arena
--#texture SHEET "assets/sheet.png"
--#texture DSHEET "assets/dancers.png"
--#tone UI "songs/ui.tone"
--#include "src/songs.lua"
--#include "src/regions.lua"
--#include "src/gfx.lua"
--#include "src/input.lua"
--#include "src/save.lua"
--#include "src/heap.lua"
--#include "src/sound.lua"
--#include "src/stage.lua"
--#include "src/play.lua"
--#include "src/pause.lua"
--#include "src/results.lua"
--#include "src/menus.lua"

-- FOUR ON THE FLOOR: a four-panel dance game for Vircon32, in Lua, built with v32lua.
--
-- Every number is an integer (--#int): time is counted in frames, positions in pixels, fractions in 1/256.
-- The music is V32SYNTH: notes, not recordings. The player moves one step per frame of main(), so the song clock is a
-- plain frame counter (src/play.lua) and arrows can never drift from the music, even if a frame is late.
-- Charts are ROM strings unpacked into tables when a song starts and dropped in one step when it ends (src/heap.lua).

-- the screens
TITLE   = 1
SELECT  = 2
OPTIONS = 3
PADTEST = 4
PLAY    = 5
RESULTS = 6

mode  = 0        -- the screen that runs
clock = 0        -- frames since this screen began
ticks = 0        -- frames since power-on

function go(m)
    mode  = m
    clock = 0
    if m == TITLE       then title_enter()
    elseif m == SELECT  then select_enter()
    elseif m == OPTIONS then options_enter()
    elseif m == PLAY    then play_enter()
    elseif m == RESULTS then results_enter()
    end
end

function start()
    define_regions()
    load_game()
    go(TITLE)
end

function frame()
    clock = clock + 1
    ticks = ticks + 1
    read_pads()
    if mode == PLAY        then play_frame()
    elseif mode == SELECT  then select_frame()
    elseif mode == TITLE   then title_frame()
    elseif mode == RESULTS then results_frame()
    elseif mode == OPTIONS then options_frame()
    else                        padtest_frame()
    end
end

function main()
    start()
    while true do
        frame()
        sound_frame()               -- the synth's step for this frame
        __rawasm__("WAIT")          -- raw, or the synth would step twice
    end
end
