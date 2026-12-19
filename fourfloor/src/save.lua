-- save.lua: best scores and options on the memory card (the game plays the same without one)
--
--   0 magic  1 version  2..17 options, 8 words a player  18 assist tick  19 20 music and effect volume, plus 1
--   32 + 8 * slot: song id (a hash of its title, so the setlist can be reordered), four scores, four grades (1..7, 0 = never played)
--   packed 4 bits each with the full-combo bit (8)

MAGIC     = 0x4F0F
VERSION   = 1
SLOTS     = 32

best      = {}              -- (song - 1) * 4 + difficulty: score
best_rank = {}              -- and grade + 8 for a full combo

-- per-player options
opt_speed  = { 4, 4 }       -- scroll speed in halves: 4 = x2
opt_down   = { 0, 0 }       -- 1: arrows fall down
opt_jumps  = { 0, 0 }       -- 0 all, 1 D-pad safe (no opposite panels together), 2 none
opt_fail   = { 1, 1 }       -- 1: an empty life bar ends the song
opt_sync   = { 0, 0 }       -- judge this many frames later (+) or earlier (-): for TVs and audio with lag
opt_diff   = { 1, 1 }
opt_assist = 0              -- 1: a clap on every arrow
opt_auto   = 0              -- 1: the game plays (scores are not saved); not stored

card_ok = false

function song_id(s)
    local t, h = SG_TITLE[s], 7
    for i = 1, #t do h = (h * 31 + t:byte(i)) % 1000003 end
    return h
end

-- is the card empty, or ours?
function card_is_ours()
    local t, name, blank, ours = memcard.title(), "FOUR ON THE FLOOR", true, true
    for i = 1, 20 do
        local want = 0
        if i <= #name then want = name:byte(i) end
        if t[i] ~= 0 then blank = false end
        if t[i] ~= want then ours = false end
    end
    if blank then
        memcard.title(name)
        memcard.save(0, 0)
        for i = 0, SLOTS - 1 do memcard.save(0, 32 + i * 8) end
    end
    return blank or ours
end

function clamp(v, lo, hi, default)
    if v < lo or v > hi then return default end
    return v
end

function load_game()
    for i = 1, N_SONGS * 4 do best[i] = 0; best_rank[i] = 0 end
    if not ioports.mem.connected then return end
    card_ok = card_is_ours()
    if not card_ok or memcard.load(0) ~= MAGIC or memcard.load(1) ~= VERSION then return end
    for p = 1, 2 do
        local a = p * 8 - 6
        opt_speed[p] = clamp(memcard.load(a),     2, 10, 4)
        opt_down[p]  = clamp(memcard.load(a + 1), 0, 1, 0)
        opt_jumps[p] = clamp(memcard.load(a + 2), 0, 2, 0)
        opt_fail[p]  = clamp(memcard.load(a + 3), 0, 1, 1)
        opt_sync[p]  = clamp(memcard.load(a + 4), -9, 9, 0)
        opt_diff[p]  = clamp(memcard.load(a + 5), 1, 4, 1)
    end
    opt_assist = clamp(memcard.load(18), 0, 1, 0)
    opt_music  = clamp(memcard.load(19), 1, 11, 11) - 1
    opt_sfx    = clamp(memcard.load(20), 1, 11, 11) - 1
    for s = 1, N_SONGS do
        local id = song_id(s)
        for slot = 0, SLOTS - 1 do
            local a = 32 + slot * 8
            if memcard.load(a) == id then
                local g = memcard.load(a + 5)
                for d = 1, 4 do
                    best[s * 4 - 4 + d]      = clamp(memcard.load(a + d), 0, 1000000, 0)
                    best_rank[s * 4 - 4 + d] = (g >> (d * 4 - 4)) & 15
                end
            end
        end
    end
end

function save_options()
    if not card_ok then return end
    memcard.save(MAGIC, 0)
    memcard.save(VERSION, 1)
    for p = 1, 2 do
        local a = p * 8 - 6
        memcard.save(opt_speed[p], a)
        memcard.save(opt_down[p],  a + 1)
        memcard.save(opt_jumps[p], a + 2)
        memcard.save(opt_fail[p],  a + 3)
        memcard.save(opt_sync[p],  a + 4)
        memcard.save(opt_diff[p],  a + 5)
    end
    memcard.save(opt_assist, 18)
    memcard.save(opt_music + 1, 19)
    memcard.save(opt_sfx + 1, 20)
end

function save_song(s)
    if not card_ok then return end
    local id, a = song_id(s), 0
    for slot = SLOTS - 1, 0, -1 do                  -- this song's slot, else the first free one
        local w = memcard.load(32 + slot * 8)
        if w == id then
            a = 32 + slot * 8
            break
        end
        if w == 0 then a = 32 + slot * 8 end
    end
    if a == 0 then return end
    local g = 0
    for d = 1, 4 do
        memcard.save(best[s * 4 - 4 + d], a + d)
        g = g | (best_rank[s * 4 - 4 + d] << (d * 4 - 4))
    end
    memcard.save(g, a + 5)
    memcard.save(id, a)
    save_options()
end
