-- pause.lua: the pause menu
--
-- While it is open the synth takes no steps and every channel is paused, so the music goes on from the very sample it stopped at
-- and the arrows with it. The scene behind is drawn, not played.

PAUSE_ROWS = 5
PAUSE_NAME = { "KEEP DANCING", "START OVER", "MUSIC", "EFFECTS", "BACK TO RECORDS" }
-- what pause_menu() returns
P_RESUME, P_AGAIN, P_QUIT = 1, 2, 3

-- ten little bars
function level(x, y, v, c)
    for i = 1, 10 do
        if i <= v then tint(c) else tint(0x50FFFFFF) end
        putz(DOT, x + i * 11 - 6, y, 70 + i * 4, 90 + i * 14)
    end
end

function pause_wait()
    end_blip()
    __rawasm__("WAIT")
    ticks = ticks + 1
    read_pads()
end

function draw_pause(row)
    boil = 0
    draw_scene()
    boil = 1
    box(0, 0, 640, 360, 0x9030121B)
    panel(176, 62, 288, 236, CORAL)
    panel(182, 68, 276, 224, INK)
    tint(CREAM)
    bigtextc(320, 70, "PAUSED")
    for r = 1, PAUSE_ROWS do
        local y = 84 + r * 30
        if r == row then
            panel(194, y - 4, 252, 26, 0xFF7E4A5E)
            tint(WHITE)
            local lean = ticks // 8 % 2 * 2
            put(ARROW + 3, 180 + lean, y + 9)
        end
        if r == row then tint(CREAM) else tint(0xFFC0B0BC) end
        text(208, y, PAUSE_NAME[r])
        if r == 3 or r == 4 then
            put(SPEAKER, 292, y - 1)
            if r == 3 then level(316, y + 9, opt_music, MARIGOLD) else level(316, y + 9, opt_sfx, MINT) end
        end
    end
    tint(GREY)
    if row == 3 or row == 4 then textc(320, 268, "LEFT AND RIGHT: VOLUME") else textc(320, 268, "UP AND DOWN, THEN START") end
end

function pause_menu()
    ioports.spu.cmd("pauseall")
    local row, answer = 1, 0
    pause_wait()                    -- this frame has its picture already: two would overrun the GPU
    while answer == 0 do
        draw_pause(row)
        pause_wait()
        for p = 1, 2 do
            if playing[p] then
                if menu(p, 2) then row = wrap(row + 1, 1, PAUSE_ROWS); blip(opt_sfx) end
                if menu(p, 3) then row = wrap(row - 1, 1, PAUSE_ROWS); blip(opt_sfx) end
                local by = 0
                if menu(p, 1) then by = -1 elseif menu(p, 4) then by = 1 end
                if by ~= 0 and row == 3 then
                    opt_music = clamp(opt_music + by, 0, 10, opt_music)
                    blip(opt_music)
                elseif by ~= 0 and row == 4 then
                    opt_sfx = clamp(opt_sfx + by, 0, 10, opt_sfx)
                    blip(opt_sfx)
                end
                if x_press[p] then answer = P_RESUME end
                if start_press[p] then
                    if row == 2 then answer = P_AGAIN
                    elseif row == 5 then answer = P_QUIT
                    else answer = P_RESUME end
                end
            end
        end
    end
    save_options()
    while blip_for > 0 do pause_wait() end
    if answer == P_RESUME then
        -- three, two, one: time to get back on the mat
        for i = 3, 1, -1 do
            for f = 1, 30 do
                boil = 0
                draw_scene()
                tint(MARIGOLD)
                bignum(320, 190, i, 640 - f * 8)
                pause_wait()
            end
        end
        ioports.spu.cmd("resumeall")
    end
    return answer
end
