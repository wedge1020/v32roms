-- menus.lua: title, record crate, options, pad test
--
-- Everything here works from a dance mat: left/right and up/down panels move, START confirms, X (SELECT) is for options.

-------------------------------------------------------------------------------------------------------------------- title

title_song = 1         -- whose hook plays behind the title

function title_enter()
    playing[1], playing[2] = true, false
    demo = false
    synth.stop()
    synth.volume(15)
    synth.play(SG_LOOP[title_song])
end

function title_frame()
    boil = 1
    set_beat(clock, SG_BPM[title_song])
    local pal = SG_PAL[title_song]
    draw_wall(pal, 320)
    draw_floor(pal)
    draw_dancer(0, 96, 330, true)
    draw_dancer(1, 544, 330, true)
    local z = 256
    if st_phase < 64 then z = 256 + (64 - st_phase) // 5 end
    tint(WHITE)
    putz(LOGO, 320, 112, z, z)
    panel(190, 223, 260, 36, INK)
    if ticks % 60 < 44 then
        tint(CREAM)
        bigtextc(320, 224, "PRESS START")
    end
    panel(166, 261, 308, 44, INK)
    tint(MARIGOLD)
    textc(320, 264, "2 PLAYERS: START ON BOTH PADS")
    tint(GREY)
    textc(320, 282, "MAT: MAP ARROWS TO L B A R")
    for p = 1, 2 do
        if start_press[p] then
            playing[1], playing[2] = p == 1, p == 2
            synth.sfx(UI.ok)
            go(SELECT)
            return
        end
    end
    if clock > 1200 then                       -- nobody there: show a song
        song = math.random(1, N_SONGS)
        title_song = song
        demo = true
        go(PLAY)
    end
end

------------------------------------------------------------------------------------------------------------- record crate

slide     = 256          -- the crate's position, 1/256 of a record
since     = 0            -- frames since the selection last moved
previewed = 0

function select_enter()
    slide = song * 256
    since = 0
    previewed = 0
end

function meter_row(x, y, n, c)
    for i = 1, n do
        tint(c)
        put(SHOE, x + i * 15 - 15, y)
    end
end

function select_frame()
    boil = 1
    local pal = SG_PAL[song]
    for p = 1, 2 do
        if not playing[p] then
            if start_press[p] then
                playing[p] = true
                start_press[p] = false
                synth.sfx(UI.join)
            end
        else
            local old, d = song, opt_diff[p]
            if menu(p, 1) then song = song - 1 end
            if menu(p, 4) then song = song + 1 end
            if song < 1 then song = N_SONGS; slide = slide + N_SONGS * 256 end
            if song > N_SONGS then song = 1; slide = slide - N_SONGS * 256 end
            if menu(p, 2) and d < 4 then d = d + 1 end
            if menu(p, 3) and d > 1 then d = d - 1 end
            if song ~= old or d ~= opt_diff[p] then
                synth.sfx(UI.move)
                if song ~= old then since = 0 end
                opt_diff[p] = d
            end
            if x_press[p] then
                synth.stop()
                synth.sfx(UI.ok)
                previewed = 0
                go(OPTIONS)
                return
            end
        end
    end

    -- the hook starts when the crate has been still for a moment
    since = since + 1
    if since == 1 and previewed ~= song then synth.stop() end
    if since == 22 and previewed ~= song then
        synth.play(SG_LOOP[song])
        previewed = song
        clock = 0
    end
    set_beat(clock, SG_BPM[song])
    if previewed ~= song then st_phase = 255 end

    draw_wall(pal, 320)
    panel(-12, -14, 664, 50, INK)
    tint(CREAM)
    bigtext(12, -2, "PICK A RECORD")
    tint(GREY)
    textr(628, 7, "START: DANCE    X: OPTIONS")

    -- the crate: seven sleeves around the chosen one
    local goal = song * 256
    slide = slide + (goal - slide) // 5
    if slide < goal then slide = slide + 1 end
    panel(-12, 60, 664, 86, 0x8030121B)
    local near = (slide + 128) // 256
    for pass = 1, 2 do
        for k = -3, 3 do
            if (pass == 2) == (k == 0) then
                local s, dx = near + k, (near + k) * 256 - slide
                local i = (s - 1) % N_SONGS + 1
                local a = dx
                if a < 0 then a = -a end
                local z = 190
                if a < 256 then z = 190 + (256 - a) * 150 // 256 end
                if k == 0 and st_phase < 90 and since > 22 then z = z + (90 - st_phase) // 6 end
                local push = dx
                if push > 256 then push = 256 elseif push < -256 then push = -256 end
                if k == 0 then tint(WHITE) else tint(0xFFB0A8B0) end
                putz(EMBLEM + SG_EMBLEM[i], 320 + dx * 82 // 256 + push * 40 // 256, 103, z, z)
            end
        end
    end

    panel(80, 168, 480, 188, INK)
    tint(CREAM)
    bigtextc(320, 172, SG_TITLE[song])
    tint(MARIGOLD)
    local w = width(SG_ARTIST[song]) + width(SG_GENRE[song]) + 100
    local x = text(320 - w // 2, 206, SG_ARTIST[song])
    tint(GREY)
    x = text(x + 16, 206, SG_GENRE[song])
    tint(CREAM)
    x = numl(x + 16, 206, SG_BPM[song])
    tint(GREY)
    text(x + 4, 206, "BPM")

    for d = 1, 4 do
        local y, k = 206 + d * 25, song * 4 - 4 + d
        local here = (playing[1] and opt_diff[1] == d) or (playing[2] and opt_diff[2] == d)
        if here then panel(148, y - 4, 344, 26, 0xFF5E3A46) end
        local c = DIFF_COLOR[d]
        tint(c)
        text(158, y, DIFF_NAME[d])
        if not here then c = fade(c, 130) end
        meter_row(230, y + 1, SG_METER[k], c)
        tint(CREAM)
        if best[k] > 0 then
            numr(450, y, best[k])
            tint(MARIGOLD)
            text(456, y, RANK_NAME[best_rank[k] & 7])
            if best_rank[k] > 7 then
                tint(CORAL)
                put(STAR, 480, y + 9)
            end
        end
        local lean = 0
        if st_phase < 100 then lean = 3 end
        for p = 1, 2 do
            if playing[p] and opt_diff[p] == d then
                tint(CREAM)
                if p == 1 then
                    put(ARROW + 3, 132 + lean, y + 9)
                    textr(114 - 8, y, "P1")
                else
                    put(ARROW + 4, 508 - lean, y + 9)
                    text(536, y, "P2")
                end
            end
        end
    end
    local q = 2
    if playing[2] then q = 1 end
    if not (playing[1] and playing[2]) then
        panel(562, 334, 90, 36, INK)
        tint(CREAM)
        if q == 2 then textc(602, 339, "P2: START") else textc(602, 339, "P1: START") end
    end

    if (start_press[1] and playing[1]) or (start_press[2] and playing[2]) then
        synth.stop()
        synth.sfx(UI.ok)
        title_song = song
        save_options()
        go(PLAY)
    end
end

RANK_NAME = { "S+", "S", "A", "B", "C", "D", "F" }

----------------------------------------------------------------------------------------------------------------- options

OPT_ROWS   = 12
OPT_NAME   = { "SPEED", "SCROLL", "JUMPS", "FAIL OUT", "JUDGE TIMING", "ASSIST CLAP", "AUTO PLAY", "MUSIC", "EFFECTS", "PAD TEST", "BACK TO RECORDS", "QUIT TO TITLE" }
SPEED_NAME = { "", "X1", "X1.5", "X2", "X2.5", "X3", "X3.5", "X4", "X4.5", "X5" }
JUMP_NAME  = { "ALL", "D-PAD SAFE", "NONE" }
OPT_HELP   = {
    "HOW FAST THE ARROWS MOVE", "ARROWS RISE OR FALL",
    "D-PAD SAFE: NEVER LEFT+RIGHT OR UP+DOWN AT ONCE", "THE SONG ENDS WHEN THE LIFE BAR IS EMPTY",
    "TOO MANY LATES: RAISE IT. TOO MANY EARLIES: LOWER IT", "A CLAP ON EVERY ARROW",
    "THE CONSOLE DANCES, SCORES ARE NOT SAVED", "HOW LOUD THE SONGS ARE", "HOW LOUD THE OTHER SOUNDS ARE", "SEE WHAT YOUR MAT'S PANELS SEND", "", "" }
cursor = { 1, 1 }

function options_enter() cursor[1], cursor[2] = 1, 1 end

function wrap(v, lo, hi)
    if v < lo then return hi elseif v > hi then return lo end
    return v
end

function change(p, row, by)
    if row == 1 then opt_speed[p] = clamp(opt_speed[p] + by, 2, 10, opt_speed[p])
    elseif row == 2 then opt_down[p] = 1 - opt_down[p]
    elseif row == 3 then opt_jumps[p] = wrap(opt_jumps[p] + by, 0, 2)
    elseif row == 4 then opt_fail[p] = 1 - opt_fail[p]
    elseif row == 5 then opt_sync[p] = clamp(opt_sync[p] + by, -9, 9, opt_sync[p])
    elseif row == 6 then opt_assist = 1 - opt_assist
    elseif row == 7 then opt_auto = 1 - opt_auto
    elseif row == 8 then opt_music = clamp(opt_music + by, 0, 10, opt_music)
    elseif row == 9 then opt_sfx = clamp(opt_sfx + by, 0, 10, opt_sfx)
    end
end

function on_off(x, y, v)
    if v == 1 then textc(x, y, "ON") else textc(x, y, "OFF") end
end

function option_value(p, row, x, y)
    if row == 1 then textc(x, y, SPEED_NAME[opt_speed[p]])
    elseif row == 2 then
        if opt_down[p] == 1 then textc(x, y, "DOWN") else textc(x, y, "UP") end
    elseif row == 3 then textc(x, y, JUMP_NAME[opt_jumps[p] + 1])
    elseif row == 4 then on_off(x, y, opt_fail[p])
    elseif row == 5 then
        local v = opt_sync[p]
        if v < 0 then text(x - 14, y, "-") elseif v > 0 then text(x - 14, y, "+") end
        if v < 0 then v = -v end
        numl(x - 4, y, v)
    elseif row == 6 then on_off(x, y, opt_assist)
    elseif row == 7 then on_off(x, y, opt_auto)
    elseif row == 8 then numl(x - 6, y, opt_music)
    elseif row == 9 then numl(x - 6, y, opt_sfx)
    end
end

function options_frame()
    boil = 1
    set_beat(clock, 120)
    draw_wall(SG_PAL[song], 320)
    panel(56, 12, 528, 338, INK)
    tint(CREAM)
    bigtext(84, 24, "OPTIONS")
    local two = playing[1] and playing[2]
    if two then
        tint(MARIGOLD)
        textc(400, 34, "P1")
        textc(510, 34, "P2")
    end
    for p = 1, 2 do
        if playing[p] then
            local x = 455
            if two then x = 290 + p * 110 end
            local y = 36 + cursor[p] * 22
            if cursor[p] < 10 then panel(x - 54, y - 3, 108, 24, 0xFF7E4A5E) end
            if p == 1 or not two then panel(74, y - 3, 204, 24, 0xFF5E3A46) end
        end
    end
    for r = 1, OPT_ROWS do
        local y = 36 + r * 22
        tint(CREAM)
        text(84, y, OPT_NAME[r])
        if two and cursor[2] == r then
            tint(CORAL)
            text(282, y, "P2")
        end
        tint(MARIGOLD)
        if two then
            option_value(1, r, 400, y)
            option_value(2, r, 510, y)
        elseif playing[1] then option_value(1, r, 455, y)
        else option_value(2, r, 455, y)
        end
    end
    local lead = 1
    if not playing[1] then lead = 2 end
    tint(GREY)
    textc(320, 322, OPT_HELP[cursor[lead]])

    for p = 1, 2 do
        if playing[p] then
            local c = cursor[p]
            if menu(p, 2) then cursor[p] = wrap(c + 1, 1, OPT_ROWS); synth.sfx(UI.move) end
            if menu(p, 3) then cursor[p] = wrap(c - 1, 1, OPT_ROWS); synth.sfx(UI.move) end
            local by = 0
            if menu(p, 1) then by = -1 elseif menu(p, 4) then by = 1 end
            if by ~= 0 and c < 10 then
                change(p, c, by)
                synth.sfx(UI.move)
            end
            if x_press[p] or start_press[p] then
                if start_press[p] and c == 10 then
                    synth.sfx(UI.ok)
                    go(PADTEST)
                    return
                end
                synth.sfx(UI.back)
                save_options()
                if start_press[p] and c == 12 then go(TITLE) else go(SELECT) end
                return
            end
        end
    end
end

---------------------------------------------------------------------------------------------------------------- pad test

function lamp(x, y, name, on)
    if on then panel(x, y, 36, 24, MARIGOLD) else panel(x, y, 36, 24, 0xFF5E3A46) end
    if on then tint(INK) else tint(CREAM) end
    textc(x + 17, y + 2, name)
end

function padtest_frame()
    boil = 1
    set_beat(clock, 120)
    draw_wall(SG_PAL[song], 320)
    panel(26, 8, 588, 344, INK)
    tint(CREAM)
    bigtextc(320, 16, "PAD TEST")
    for p = 1, 2 do
        ioports.inp.gamepad = p - 1
        local cx, b = 20 + p * 200 - 40, p * 4 - 4
        if p == 2 then cx = 460 end
        tint(GREY)
        if p == 1 then textc(cx, 44, "PAD 1") else textc(cx, 44, "PAD 2") end
        for lane = 1, 4 do
            local x, y = cx, 130
            if lane == 1 then x = cx - 54 elseif lane == 4 then x = cx + 54 elseif lane == 2 then y = 184 else y = 76 + 8 end
            panel(x - 28, y - 22, 56, 56, 0xFF46324E)
            if panel_held[b + lane] then tint(WHITE) else tint(0x50FFFFFF) end
            put(ARROW + (lane - 1) % 4 * 4 + lane - 1, x, y + 6)
        end
        local x = cx - 92
        lamp(x,       226, "L", ioports.inp.L > 0)
        lamp(x + 38,  226, "B", ioports.inp.B > 0)
        lamp(x + 76,  226, "A", ioports.inp.A > 0)
        lamp(x + 114, 226, "R", ioports.inp.R > 0)
        lamp(x + 152, 226, "X", ioports.inp.X > 0)
        lamp(x,       252, "LT", ioports.inp.left > 0)
        lamp(x + 38,  252, "DN", ioports.inp.down > 0)
        lamp(x + 76,  252, "UP", ioports.inp.up > 0)
        lamp(x + 114, 252, "RT", ioports.inp.right > 0)
        lamp(x + 152, 252, "ST", ioports.inp.START > 0)
    end
    tint(CREAM)
    textc(320, 284, "MAP LEFT DOWN UP RIGHT TO L B A R: ANY TWO PANELS WORK TOGETHER")
    tint(GREY)
    textc(320, 302, "LT DN UP RT IS THE D-PAD: THE CONSOLE DROPS OPPOSITE DIRECTIONS")
    textc(320, 322, "HOLD START TO LEAVE")
    if start_held[1] == 45 or start_held[2] == 45 or x_press[1] and clock > 60 and start_held[1] > 0 then go(OPTIONS) end
end
