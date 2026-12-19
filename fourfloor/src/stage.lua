-- stage.lua: the club behind everything: sunburst, mirror ball, lit floor and the dancer

st_beat  = 0         -- beat number of the music that plays
st_phase = 0         -- 0..255 inside the beat
st_spin  = 0         -- sunburst angle, 1/1000 radian
pose     = 0         -- the dancer's drawing, and how long it stays before idling again
pose_for = 0

-- the beat from a frame count and a tempo
function set_beat(frames, bpm)
    if frames < 0 then
        st_beat  = 0
        st_phase = 255
        return
    end
    local n = frames * bpm
    st_beat  = n // 3600
    st_phase = n % 3600 * 256 // 3600
end

function strike(p, frames)
    pose = p
    pose_for = frames
end

function draw_wall(pal, cx)
    ioports.gpu.clear(PAL_WALL[pal])
    st_spin = (st_spin + 3) % 6283
    tint(PAL_RAY[pal])
    for i = 0, 8 do putr(WEDGE, cx, 150, st_spin + i * 698, 400, 330) end
end

function draw_floor(pal)
    -- the two tile sets swap colors on the beat and glow at its start
    local a, b = PAL_A[pal], PAL_B[pal]
    if st_beat % 2 == 1 then a, b = b, a end
    box(0, 260, 640, 100, INK)
    tint(a)
    put(FLOOR, 0, 260)
    tint(fade(b, 255 - st_phase // 2))
    put(FLOOR + 1, 0, 260)
end

function draw_ball(cx)
    tint(WHITE)
    if SG_WHO[song] == 1 then
        -- the alien's ride
        local sway = ticks % 240
        if sway > 119 then sway = 239 - sway end
        putr(UFO, cx + sway // 8 - 7, 48, sway * 2 - 119, 256, 256)
        return
    end
    box(cx - 1, 0, 3, 12, INK)
    put(BALL, cx, 52)
    local k = (ticks // 6) % 4
    tint(fade(WHITE, 255 - (ticks % 6) * 40))
    put(STAR, cx - 24 + k * 14, 34 + (k * 37) % 40)
end

-- the dancers ---------------------------------------------------------------------------------------------------------
-- 18 drawings each, on their own sheet: 0 1 idle, 2..5 the four panels, 6 point, 7 spread, 8 cheer, 9 slump, 10 11 arm roll,
-- 12 hips, 13 kick, 14 glide, 15 jump, 16 drop, 17 robot. +32 is the mirror image.
-- A routine is 16 half beats (two bars of 4/4 at this speed).

ROUTINES = 8
ROUTINE = {
    2, 0, 5, 1,       2, 0, 5, 1,       6, 6, 38, 38,     6, 38, 6, 38,        -- side steps, then point
    10, 11, 10, 11,   42, 43, 42, 43,   10, 11, 42, 43,   6, 6, 38, 38,        -- arm rolls
    12, 44, 12, 44,   12, 12, 44, 44,   12, 44, 12, 44,   3, 3, 15, 8,         -- hips, down, jump
    0, 13, 1, 45,     0, 13, 1, 45,     7, 7, 39, 39,     13, 45, 8, 8,        -- kicks
    14, 14, 14, 0,    46, 46, 46, 1,    14, 14, 46, 46,   16, 16, 15, 7,       -- glide and drop
    17, 17, 49, 49,   17, 49, 17, 49,   17, 17, 4, 4,     49, 49, 36, 36,      -- robot
    3, 15, 3, 15,     2, 5, 2, 5,       3, 15, 35, 47,    8, 40, 8, 40,        -- jumps
    4, 2, 36, 34,     12, 44, 6, 6,     16, 16, 48, 48,   10, 11, 6, 38 }      -- a bit of everything

DRIFT = { 0, 0, -7, 0, 0, 7, 0, 0, 0, 0, 0, 0, -5, 0, 12, 0, 0, 0 }             -- pixels to the side, by drawing

-- who: 0 the dancer, 1 the alien. hot: dances routines; otherwise idles and answers the player's steps
function draw_dancer(who, cx, y, hot)
    local half = st_beat * 2 + st_phase // 128
    local p = pose
    if pose_for > 0 then
        pose_for = pose_for - 1
    elseif hot then
        local r = (st_beat // 8 * 3 + song + who * 2) % ROUTINES
        p = ROUTINE[r * 16 + half % 16 + 1]
    else
        p = st_beat % 2
        if st_beat % 4 > 1 then p = p + 32 end
    end
    local flip = 256
    if p > 31 then
        p = p - 32
        flip = -256
    end
    local dx = DRIFT[p + 1]
    if p == 14 then dx = (half % 16) * 3 - 20 end
    if flip < 0 then dx = -dx end
    -- a little squash at the start of every half beat
    local dip = (127 - st_phase % 128) // 16
    tint(fade(INK, 110))
    putz(DOT, cx + dx, y - 2, 1250 - dip * 24, 190)
    tint(WHITE)
    ioports.gpu.texture = DSHEET
    local id = DANCER
    if who == 1 then id = ALIEN end
    putz(id + p, cx + dx, y, flip + flip * dip // 100, 256 - dip * 3)
    ioports.gpu.texture = SHEET
end

function draw_stage(pal, cx)
    draw_wall(pal, cx)
    draw_floor(pal)
    if mode == PLAY then draw_ball(cx) end
end
