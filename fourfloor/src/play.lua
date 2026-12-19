-- play.lua: the song: clock, judging, scoring and the note fields

LANE_W   = 52
REC_Y    = 70            -- receptors, scrolling up
REC_Y_D  = 278           -- receptors, scrolling down
HOT_COMBO = 12           -- from this combo the dancer does routines, not just the player's steps
LEAD_IN  = 150           -- frames before the song starts

-- timing windows in frames (1 frame = 16.7 ms), either side of the note
W_FLAWLESS = 1
W_PERFECT  = 2
W_GREAT    = 5
W_GOOD     = 8
HOLD_GRACE = 14          -- a hold survives this many frames with the panel up

-- judgements, also the JUDGE sprite order (+1)
J_FLAWLESS, J_PERFECT, J_GREAT, J_GOOD, J_MISS, J_HELD, J_DROP = 1, 2, 3, 4, 5, 6, 7
J_POINTS = { 10, 9, 5, 2, 0, 10, 0 }
J_LIFE   = { 8, 6, 3, 0, -55, 8, -30 }
J_COLOR  = { CREAM, MARIGOLD, MINT, SKY, CORAL, CREAM, CORAL }

-- note states
S_WAIT, S_HIT, S_MISS, S_HOLD, S_DROP = 0, 1, 2, 3, 4

song      = 1
now       = 0            -- the song clock: frames since the music started (negative: lead-in)
song_end  = 0
demo      = false        -- attract mode
playing   = { true, false }
end_wait  = 0

-- one table per player, made when a song starts and dropped when it ends
nt = { false, false }    -- frame of the arrow
nl = { false, false }    -- lane 1..4
nh = { false, false }    -- frame where its hold ends, or 0
nq = { false, false }    -- color: 1/4, 1/8, 1/16, other
ns = { false, false }    -- state

n_notes  = { 0, 0 }
first    = { 1, 1 }      -- notes before this one are done
ppf      = { 0, 0 }      -- scroll speed: pixels a frame, in 1/256
field_x  = { 0, 0 }      -- center of the note field
points   = { 0, 0 }
total    = { 1, 1 }      -- points of a perfect run
score    = { 0, 0 }
combo    = { 0, 0 }
maxcombo = { 0, 0 }
life     = { 0, 0 }
out      = { false, false }       -- failed
failed_at = { 0, 0 }
tally    = { { 0, 0, 0, 0, 0, 0, 0 }, { 0, 0, 0, 0, 0, 0, 0 } }
n_early  = { 0, 0 }
n_late   = { 0, 0 }
j_kind   = { 0, 0 }      -- judgement on show, its age, and early/late
j_age    = { 99, 99 }
j_side   = { 0, 0 }
hold_i   = { 0, 0, 0, 0, 0, 0, 0, 0 }      -- (p - 1) * 4 + lane: the note being held
hold_up  = { 0, 0, 0, 0, 0, 0, 0, 0 }
burst    = { 99, 99, 99, 99, 99, 99, 99, 99 }
burst_c  = { 0, 0, 0, 0, 0, 0, 0, 0 }

--------------------------------------------------------------------------------------------------------- unpacking a chart

-- value of character i of a chart string (tools/mkcharts.py)
function code(s, i)
    local c = s:byte(i)
    if c > 92 then c = c - 1 end
    return c - 35
end

-- D-pad safe: an arrow whose opposite panel is busy moves to a free panel of the other axis (0: none, drop it)
function safe_lane(lane, mask, busy)
    local other = 5 - lane
    if mask & (1 << other - 1) == 0 and busy[other] == 0 then return lane end
    for try = 2, 3 do
        local l = try
        if lane == 2 or lane == 3 then l = try * 3 - 5 end       -- 1, 4
        if mask & (1 << l - 1) == 0 and busy[l] == 0 and busy[5 - l] == 0 then return l end
    end
    return 0
end

function load_chart(p)
    local s     = SG_CHART[song * 4 - 4 + opt_diff[p]]
    local bpm   = SG_BPM[song]
    local den   = bpm * 48
    local jumps = opt_jumps[p]
    local t, l, h, q, st = {}, {}, {}, {}, {}
    local held, busy = { 0, 0, 0, 0 }, { 0, 0, 0, 0 }            -- row where each lane's hold ends
    local n, row, i, len, holds = 0, 0, 1, #s, 0
    while i < len do
        row = row + code(s, i)
        local m, hm = code(s, i + 1), 0
        i = i + 2
        if m > 15 then
            m  = m - 16
            hm = code(s, i)
            i  = i + 1
        end
        if m > 0 then
            -- the frame the synth rounds this row to (v32synth.c: lround (beats * 3600 / tempo))
            local frame, quant = (row * 7200 + bpm * 24) // den, 4
            local r = row % 24
            if r == 0 then quant = 1 elseif r == 12 then quant = 2 elseif r % 6 == 0 then quant = 3 end
            for k = 1, 4 do
                if held[k] > 0 and held[k] + 6 < row then held[k] = 0 end
                busy[k] = held[k]
            end
            local mask, left = 0, m
            for k = 1, 4 do
                local bit = 1 << k - 1
                if m & bit ~= 0 then
                    local hend, lane = 0, k
                    if hm & bit ~= 0 then
                        hend = row + code(s, i) * 3
                        i = i + 1
                    end
                    if jumps == 1 then
                        lane = safe_lane(k, mask, busy)
                        if lane > 0 and lane ~= k and left & (1 << lane - 1) ~= 0 then lane = 0 end
                    elseif jumps == 2 and mask ~= 0 then
                        lane = 0
                    end
                    left = left & ~bit
                    if lane > 0 then
                        mask = mask | (1 << lane - 1)
                        n = n + 1
                        t[n]  = frame
                        l[n]  = lane
                        q[n]  = quant
                        st[n] = 0
                        if hend > 0 then
                            held[lane] = hend
                            h[n] = (hend * 7200 + bpm * 24) // den
                            holds = holds + 1
                        else
                            h[n] = 0
                        end
                    end
                end
            end
        end
    end
    nt[p], nl[p], nh[p], nq[p], ns[p] = t, l, h, q, st
    n_notes[p] = n
    total[p] = (n + holds) * 10
    if total[p] == 0 then total[p] = 10 end
end

-------------------------------------------------------------------------------------------------------------------- start

function play_enter()
    heap_open()
    boil = 0
    if playing[1] and playing[2] then
        field_x[1], field_x[2] = 124, 516
    else
        field_x[1], field_x[2] = 156, 156
    end
    for p = 1, 2 do
        points[p], score[p], combo[p], maxcombo[p], life[p] = 0, 0, 0, 0, 500
        first[p], j_age[p], n_early[p], n_late[p] = 1, 99, 0, 0
        out[p] = false
        for k = 1, 7 do tally[p][k] = 0 end
        if playing[p] then
            load_chart(p)
            -- x1 is 48 pixels a beat; speed is in halves
            ppf[p] = opt_speed[p] * 24 * SG_BPM[song] * 256 // 3600
        end
    end
    for i = 1, 8 do hold_i[i], hold_up[i], burst[i] = 0, 0, 99 end
    now      = -LEAD_IN
    song_end = SG_FRAMES[song]
    end_wait = 0
    pose_for = 0
    synth.stop()
    synth.volume(15)
end

-- leave the song: nothing may point into the arena when it goes
function play_leave(m)
    for p = 1, 2 do nt[p], nl[p], nh[p], nq[p], ns[p] = false, false, false, false, false end
    heap_close()
    go(m)
end

------------------------------------------------------------------------------------------------------------------ judging

function award(p, j)
    tally[p][j] = tally[p][j] + 1
    points[p] = points[p] + J_POINTS[j]
    score[p]  = points[p] * 100000 // total[p] * 10
    local v = life[p] + J_LIFE[j]
    if opt_diff[p] == 1 and J_LIFE[j] < 0 then v = v - J_LIFE[j] // 2 end     -- easy charts forgive
    if v > 1000 then v = 1000 end
    if v <= 0 then
        v = 0
        if opt_fail[p] == 1 and not demo and not out[p] then
            out[p] = true
            failed_at[p] = now
            synth.sfx(UI.lose)
        end
    end
    life[p] = v
    j_kind[p], j_age[p] = j, 0
    if j < J_GOOD then
        combo[p] = combo[p] + 1
        if combo[p] > maxcombo[p] then maxcombo[p] = combo[p] end
    elseif j == J_GOOD or j == J_MISS then
        combo[p] = 0
    end
end

function press(p, lane, t)
    local pt, pl, ps = nt[p], nl[p], ns[p]
    for i = first[p], n_notes[p] do
        local d = t - pt[i]
        if d < -W_GOOD then return end
        if pl[i] == lane and ps[i] == 0 and d <= W_GOOD then
            j_side[p] = 0
            if d < -W_FLAWLESS then
                j_side[p] = -1
                n_early[p] = n_early[p] + 1
            elseif d > W_FLAWLESS then
                j_side[p] = 1
                n_late[p] = n_late[p] + 1
            end
            if d < 0 then d = -d end
            local j = J_GOOD
            if d <= W_FLAWLESS then j = J_FLAWLESS
            elseif d <= W_PERFECT then j = J_PERFECT
            elseif d <= W_GREAT then j = J_GREAT end
            local k = p * 4 - 4 + lane
            burst[k], burst_c[k] = 0, J_COLOR[j]
            if nh[p][i] > 0 then
                ps[i] = S_HOLD
                hold_i[k], hold_up[k] = i, 0
            else
                ps[i] = S_HIT
            end
            award(p, j)
            if (p == 1 or not playing[1]) and combo[p] < HOT_COMBO then strike(DANCE_FOR[lane], 14) end
            return
        end
    end
end

DANCE_FOR = { 2, 3, 4, 5 }       -- the dancer's drawing for each panel

-- what the computer presses: a note is hit on its frame, a hold is held
function auto_play(p, t)
    for k = p * 4 - 3, p * 4 do
        panel_press[k] = false
        panel_held[k]  = hold_i[k] > 0
    end
    local pt, pl, ps = nt[p], nl[p], ns[p]
    for i = first[p], n_notes[p] do
        if pt[i] > t then return end
        if ps[i] == 0 then
            panel_press[p * 4 - 4 + pl[i]] = true
            panel_held[p * 4 - 4 + pl[i]]  = true
        end
    end
end

function judge(p)
    -- what is heard and seen this instant is the frame before the one being prepared
    local t = now - 1 - opt_sync[p]
    if demo or opt_auto == 1 then auto_play(p, t) end
    for lane = 1, 4 do
        if panel_press[p * 4 - 4 + lane] then press(p, lane, t) end
    end
    local pt, ph, ps = nt[p], nh[p], ns[p]
    -- holds
    for k = p * 4 - 3, p * 4 do
        local i = hold_i[k]
        if i > 0 then
            if panel_held[k] then hold_up[k] = 0 else hold_up[k] = hold_up[k] + 1 end
            if t >= ph[i] then
                ps[i] = S_HIT
                hold_i[k] = 0
                burst[k], burst_c[k] = 0, CREAM
                award(p, J_HELD)
            elseif hold_up[k] > HOLD_GRACE then
                ps[i] = S_DROP
                hold_i[k] = 0
                award(p, J_DROP)
            end
        end
    end
    -- arrows that went by
    local n, i = n_notes[p], first[p]
    while i <= n and pt[i] < t - W_GOOD do
        if ps[i] == 0 then
            ps[i] = S_MISS
            j_side[p] = 0
            if ph[i] > 0 then tally[p][J_DROP] = tally[p][J_DROP] + 1 end
            award(p, J_MISS)
        end
        i = i + 1
    end
    -- forget the ones that are off the screen
    i = first[p]
    while i <= n and ps[i] ~= 0 and ps[i] ~= S_HOLD and pt[i] < t - 60 and ph[i] < t - 60 do i = i + 1 end
    first[p] = i
end

----------------------------------------------------------------------------------------------------------------- drawing

-- the bar of a hold, from y to y2 pixels after the receptor; its tip is exactly where the hold ends.
-- mint: to come, marigold: held, coral: held but the panel is up (step back on!), grey: lost
function draw_hold(x, ry, y, y2, down, s, up)
    if y2 <= y then return end
    if s == S_WAIT then tint(MINT)
    elseif s ~= S_HOLD then tint(GREY)
    elseif up > 0 then tint(CORAL)
    else tint(MARIGOLD) end
    local tip = 18
    if y2 - y < tip then tip = y2 - y end
    local z = tip * 256 // 18
    if y2 > 330 then y2 = 330 end
    local body = y2 - tip - y
    if down then
        if body > 0 then putz(HOLDBODY, x, ry - y - body, 256, body * 32) end
        putz(HOLDCAP, x, ry - y2 + tip, 256, -z)
    else
        if body > 0 then putz(HOLDBODY, x, ry + y, 256, body * 32) end
        putz(HOLDCAP, x, ry + y2 - tip, 256, z)
    end
end

function draw_field(p)
    local cx, down = field_x[p], opt_down[p] == 1
    local x0 = cx - LANE_W * 2 + LANE_W // 2
    local ry = REC_Y
    if down then ry = REC_Y_D end
    local base = p * 4 - 4
    panel(cx - 114, -12, 228, 384, 0xD830121B)
    if out[p] then return end

    -- receptors: they light on the beat and when stepped on
    for lane = 1, 4 do
        local x = x0 + (lane - 1) * LANE_W
        tint(WHITE)
        if panel_held[base + lane] then putz(RECEP + lane - 1, x, ry, 236, 236) else put(RECEP + lane - 1, x, ry) end
        if panel_held[base + lane] then
            tint(0x90FFFFFF)
            putz(RECEPW + lane - 1, x, ry, 236, 236)
        elseif st_phase < 80 then
            tint(fade(WHITE, 80 - st_phase))
            put(RECEPW + lane - 1, x, ry)
        end
    end

    -- judgement, early/late, combo: under the arrows, so nothing hides a step
    local a, jy = j_age[p], 172
    if a < 40 then
        local z = 210
        if a < 5 then z = 290 - a * 16 end
        tint(WHITE)
        if a > 30 then tint(fade(WHITE, (40 - a) * 25)) end
        putz(JUDGE + j_kind[p] - 1, cx, jy, z, z)
        if j_side[p] ~= 0 and j_kind[p] < J_MISS then
            if j_side[p] < 0 then
                tint(SKY)
                textc(cx, jy + 13, "EARLY")
            else
                tint(CORAL)
                textc(cx, jy + 13, "LATE")
            end
        end
        j_age[p] = a + 1
    end
    if combo[p] > 3 then
        local z = 230
        if a < 4 then z = 290 - a * 15 end
        if combo[p] >= 100 then tint(MARIGOLD) else tint(CREAM) end
        bignum(cx, jy + 54, combo[p], z)
        tint(WHITE)
        put(COMBO, cx, jy + 84)
    end

    -- arrows, from the first that matters to the first that is below the screen
    local pt, pl, ph, pq, ps = nt[p], nl[p], nh[p], nq[p], ns[p]
    local v, last = ppf[p], now + 330 * 256 // ppf[p]
    for i = first[p], n_notes[p] do
        local t = pt[i]
        if t > last then break end
        local s = ps[i]
        if s ~= S_HIT then
            -- // 256 and not >> 8: the shift does not keep the sign, and arrows past the receptors are negative
            local y, held = (t - now) * v // 256, s == S_HOLD
            local x, e = x0 + (pl[i] - 1) * LANE_W, ph[i]
            local arrow = ARROW + pq[i] * 4 + pl[i] - 5
            if held then
                -- the head waits on its receptor, under the bar, so the bar's tip can be watched all the way in
                y = 0
                tint(WHITE)
                put(arrow, x, ry)
            end
            if e > 0 then draw_hold(x - 18, ry, y, (e - now) * v // 256, down, s, hold_up[base + pl[i]]) end
            if not held then
                if down then y = -y end
                if s == S_WAIT then tint(WHITE) else tint(0x60FFFFFF) end
                put(arrow, x, ry + y)
            end
        end
    end

    -- hit bursts
    ioports.gpu.blending("add")
    for lane = 1, 4 do
        local k = base + lane
        local b = burst[k]
        if b < 12 then
            tint(fade(burst_c[k], 220 - b * 18))
            putz(BURST, x0 + (lane - 1) * LANE_W, ry, 170 + b * 12, 170 + b * 12)
            burst[k] = b + 1
        end
    end
    ioports.gpu.blending("alpha")
end

function draw_hud(p)
    local x, full = field_x[p] - 104, life[p] * 200 // 1000
    local c = MINT
    if life[p] < 300 then c = CORAL elseif life[p] >= 1000 then c = MARIGOLD end
    tint(WHITE)
    put(LIFEBAR, x - 4, 3)
    if st_phase < 100 and full > 4 then full = full - 3 end
    if full > 0 then
        box(x + 4, 10, full, 10, c)
        box(x + 6, 12, full - 4, 2, 0x70FFFFFF)
    end
    panel(field_x[p] - 114, 324, 228, 44, INK)
    score7(field_x[p] + 106, 326, score[p], CREAM)
    tint(DIFF_COLOR[opt_diff[p]])
    text(x - 2, 327, DIFF_NAME[opt_diff[p]])
    tint(GREY)
    if demo then
        text(x - 2, 342, "DEMO")
    elseif opt_auto == 1 then
        text(x - 2, 342, "AUTO")
    elseif p == 1 then
        text(x - 2, 342, "PLAYER 1")
    else
        text(x - 2, 342, "PLAYER 2")
    end
    if out[p] then
        tint(WHITE)
        put(GRADE + 6, field_x[p], 150)
        tint(CREAM)
        textc(field_x[p], 200, "FAILED")
    end
end

function draw_song_plate(cx, w)
    panel(cx - w // 2, 324, w, 44, INK)
    tint(CREAM)
    textc(cx, 327, SG_TITLE[song])
    box(cx - w // 2 + 8, 348, w - 16, 5, 0xFF5A4A60)
    if now > 0 then box(cx - w // 2 + 8, 348, (w - 16) * now // song_end, 5, MARIGOLD) end
end

------------------------------------------------------------------------------------------------------------------- frame

-- everything but the lead-in words; the pause menu draws it too
function draw_scene()
    local two, cx, lead = playing[1] and playing[2], 448, 1
    if two then cx = 320 end
    if not playing[1] then lead = 2 end
    draw_stage(SG_PAL[song], cx)
    draw_dancer(SG_WHO[song], cx, 318, combo[lead] >= HOT_COMBO)
    if two then draw_song_plate(320, 150) else draw_song_plate(cx, 220) end
    for p = 1, 2 do
        if playing[p] then
            draw_field(p)
            draw_hud(p)
        end
    end
end

function play_frame()
    now = now + 1
    if now == 0 then synth.play(SG_PLAY[song]) end
    set_beat(now, SG_BPM[song])

    local alive, two = false, playing[1] and playing[2]
    for p = 1, 2 do
        if playing[p] and not out[p] then
            judge(p)
            alive = true
        end
    end
    if opt_assist == 1 then assist() end

    local cx = 448
    if two then cx = 320 end
    local lead = 1
    if not playing[1] then lead = 2 end
    if not alive then strike(9, 2)
    elseif combo[lead] > 0 and combo[lead] % 50 == 0 and j_age[lead] < 3 then strike(8, 40) end
    draw_scene()

    if now < 0 then
        tint(WHITE)
        if now < -60 then
            put(BANNER, cx, 190)
            if now < -100 and not demo then
                panel(cx - 70, 214, 140, 24, INK)
                tint(CREAM)
                textc(cx, 217, "START: PAUSE")
            end
        else
            putz(BANNER + 1, cx, 190, 256 - now % 8 * 4, 256)
        end
    end

    if demo then
        tint(CREAM)
        if ticks % 60 < 40 then textc(cx, 112, "PRESS START") end
        if any_start() or now > 1500 then
            synth.stop()
            demo = false
            play_leave(TITLE)
        end
        return
    end

    if not alive then
        -- everybody is out: the music winds down
        end_wait = end_wait + 1
        synth.volume(15 - end_wait // 8)
        if end_wait > 110 then
            synth.stop()
            play_leave(RESULTS)
        end
    elseif now > song_end + 30 then
        play_leave(RESULTS)
    elseif (playing[1] and start_press[1]) or (playing[2] and start_press[2]) then
        local answer = pause_menu()
        if answer ~= P_RESUME then
            synth.stop()
            if answer == P_AGAIN then play_leave(PLAY) else play_leave(SELECT) end
        end
    end
end

-- a clap on every arrow of the first player's chart
function assist()
    local p = 1
    if not playing[1] then p = 2 end
    if out[p] then return end
    for i = first[p], n_notes[p] do
        local t = nt[p][i]
        if t == now then
            synth.sfx(UI.tick)
            return
        end
        if t > now then return end
    end
end
