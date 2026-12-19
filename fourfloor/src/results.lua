-- results.lua: the count, the grade and the record

rank      = { 1, 1 }        -- 1..7: S+ S A B C D F, as the GRADE sprites
full      = { false, false }
record    = { false, false }
RANK_AT   = { 950000, 880000, 780000, 650000, 500000 }

ROW_NAME  = { "FLAWLESS", "PERFECT", "GREAT", "GOOD", "MISS", "HOLDS", "DROPPED" }

function results_enter()
    local cleared = false
    for p = 1, 2 do
        if playing[p] then
            local r = 6
            for i = 5, 1, -1 do
                if score[p] >= RANK_AT[i] then r = i end
            end
            if out[p] then r = 7 else cleared = true end
            rank[p] = r
            full[p] = not out[p] and tally[p][J_GOOD] + tally[p][J_MISS] + tally[p][J_DROP] == 0
            record[p] = false
            local k = song * 4 - 4 + opt_diff[p]
            if opt_auto == 0 then
                if score[p] > best[k] then
                    best[k] = score[p]
                    record[p] = true
                end
                local old, new = best_rank[k], r
                if full[p] then new = r + 8 end
                -- keep the better grade, and a full combo once made
                if old == 0 or (r < old & 7) then old = new | (old & 8) else old = old | (new & 8) end
                best_rank[k] = old
            end
        end
    end
    if opt_auto == 0 then save_song(song) end
    synth.volume(15)
    if cleared then
        synth.play(SG_LOOP[song])
        synth.sfx(UI.crowd)
    end
    stage_clear = cleared
end

stage_clear = true

function results_column(p, cx)
    panel(cx - 124, 60, 248, 256, INK)
    local shown = clock - 10
    for i = 1, 7 do
        if shown > i * 6 then
            local y = 66 + i * 18
            tint(J_COLOR[i])
            text(cx - 112, y, ROW_NAME[i])
            tint(CREAM)
            numr(cx + 18, y, tally[p][i])
        end
    end
    if shown > 50 then
        tint(GREY)
        text(cx - 112, 212, "MAX COMBO")
        text(cx - 112, 230, "EARLY / LATE")
        tint(CREAM)
        numr(cx + 18, 212, maxcombo[p])
        numr(cx + 44, 230, n_early[p])
        textc(cx + 52, 230, "/")
        numl(cx + 60, 230, n_late[p])
    end
    tint(DIFF_COLOR[opt_diff[p]])
    textc(cx, 64, DIFF_NAME[opt_diff[p]])
    -- the score counts up for a second
    local s = score[p]
    if shown < 60 then
        s = 0
        if shown > 0 then s = score[p] // 60 * shown end
    end
    score7(cx + 62, 252, s, CREAM)
    if shown > 64 then
        local z = 256
        if shown < 76 then z = 256 + (76 - shown) * 24 end
        tint(WHITE)
        putz(GRADE + rank[p] - 1, cx + 74, 130, z, z)
        if full[p] then
            tint(MARIGOLD)
            textc(cx + 74, 174, "FULL")
            textc(cx + 74, 190, "COMBO")
        end
        if record[p] and ticks % 40 < 28 then
            tint(CORAL)
            textc(cx, 290, "NEW RECORD")
        elseif opt_auto == 1 then
            tint(GREY)
            textc(cx, 290, "AUTO PLAY: NOT SAVED")
        end
    end
end

function results_frame()
    boil = 1
    set_beat(clock, SG_BPM[song])
    local two, cx = playing[1] and playing[2], 448
    if two then cx = 320 end
    draw_stage(SG_PAL[song], cx)
    if stage_clear then
        if clock < 90 then strike(8, 2) end
    else
        strike(9, 2)
    end
    draw_dancer(SG_WHO[song], cx, 318, stage_clear)
    if two then
        results_column(1, 124)
        results_column(2, 516)
        draw_song_plate(320, 150)
    elseif playing[1] then
        results_column(1, 156)
        draw_song_plate(cx, 220)
    else
        results_column(2, 156)
        draw_song_plate(cx, 220)
    end
    tint(WHITE)
    local b = 2
    if not stage_clear then b = 4 elseif (playing[1] and full[1]) or (playing[2] and full[2]) then b = 3 end
    put(BANNER + b, 320, 32)
    if clock > 90 then
        tint(CREAM)
        if ticks % 60 < 44 then textc(cx, 112, "PRESS START") end
        if any_start() then
            synth.sfx(UI.ok)
            go(SELECT)
        end
    end
end
