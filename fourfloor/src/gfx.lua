-- gfx.lua: colors, sprites and text over the raw GPU ports (one sheet, so the texture is selected once)

INK      = rgba(27, 18, 48)
CREAM    = rgba(255, 241, 214)
CORAL    = rgba(255, 90, 74)
MARIGOLD = rgba(255, 182, 46)
MINT     = rgba(63, 214, 166)
COBALT   = rgba(59, 107, 255)
SKY      = rgba(124, 155, 255)
GREY     = rgba(150, 140, 160)
WHITE    = rgba(255, 255, 255)

-- stage palettes (setlist.txt names one per song, 0..5): wall, sunburst, floor tiles A and B
PAL_WALL = { rgba(236, 84, 70),   rgba(250, 176, 50),  rgba(38, 52, 120),  rgba(30, 150, 120), rgba(60, 24, 70),   rgba(44, 96, 190) }
PAL_RAY  = { rgba(250, 120, 80),  rgba(255, 206, 110), rgba(52, 76, 168),  rgba(52, 182, 146), rgba(200, 52, 66),  rgba(80, 136, 232) }
PAL_A    = { rgba(255, 182, 46),  rgba(255, 90, 74),   rgba(63, 214, 166), rgba(255, 241, 214), rgba(255, 182, 46), rgba(255, 241, 214) }
PAL_B    = { rgba(59, 107, 255),  rgba(63, 214, 166),  rgba(255, 90, 74),  rgba(255, 182, 46), rgba(255, 90, 74),  rgba(255, 90, 74) }

DIFF_NAME  = { "EASY", "MEDIUM", "HARD", "EXPERT" }
DIFF_COLOR = { MINT, MARIGOLD, CORAL, SKY }
QUANT      = { CORAL, SKY, MARIGOLD, MINT }       -- 1/4, 1/8, 1/16, the rest

function reg(id, x0, y0, x1, y1, hx, hy)
    ioports.gpu.region = id
    ioports.gpu.minX = x0
    ioports.gpu.minY = y0
    ioports.gpu.maxX = x1
    ioports.gpu.maxY = y1
    ioports.gpu.hotX = hx
    ioports.gpu.hotY = hy
end

function tint(c) ioports.gpu.multiply = c end

-- c with alpha a (0..255)
function fade(c, a)
    if a < 0 then a = 0 elseif a > 255 then a = 255 end
    return (c & 0xFFFFFF) | (a << 24)
end

function put(id, x, y)
    ioports.gpu.region = id
    ioports.gpu.x = x
    ioports.gpu.y = y
    ioports.gpu.draw("draw")
end

-- zoomed: sx, sy in 1/256
function putz(id, x, y, sx, sy)
    ioports.gpu.region = id
    ioports.gpu.x = x
    ioports.gpu.y = y
    ioports.gpu.scaleX = sx * 0.00390625
    ioports.gpu.scaleY = sy * 0.00390625
    ioports.gpu.draw("zoom")
end

-- rotated and zoomed: angle in 1/1000 radian
function putr(id, x, y, angle, sx, sy)
    ioports.gpu.region = id
    ioports.gpu.x = x
    ioports.gpu.y = y
    ioports.gpu.angle = angle * 0.001
    ioports.gpu.scaleX = sx * 0.00390625
    ioports.gpu.scaleY = sy * 0.00390625
    ioports.gpu.draw("rotozoom")
end

function box(x, y, w, h, c) rectfill(x, y, x + w - 1, y + h - 1, c) end

boil = 0                 -- menus: the hand-cut edges change a few times a second, like a drawn cartoon

-- a hand-cut sheet of paper: a box whose edges are drawings, stretched to length
function panel(x, y, w, h, c)
    x, y, w, h = x + 5, y + 5, w - 10, h - 10
    box(x, y, w, h, c)
    tint(c)
    local x1, y1, fx, fy = x, y, w, h
    if boil > 0 and ticks // 12 % 2 == 1 then x1, y1, fx, fy = x + w, y + h, -w, -h end
    putz(EDGE,     x1, y - 8, fx, 256)
    putz(EDGE + 1, x1, y + h, fx, 256)
    putz(EDGE + 2, x - 8, y1, 256, fy)
    putz(EDGE + 3, x + w, y1, 256, fy)
end

-- text ---------------------------------------------------------------------------------------------------------------
-- two fonts: small (FONTS, FW_S) and big (FONTB, FW_B); the caller sets the color with tint()

function width(s)
    local w = 0
    for i = 1, #s do
        local c = s:byte(i)
        if c == 32 then w = w + FW_S_SPACE else w = w + FW_S[c - 32] end
    end
    return w
end

function bigwidth(s)
    local w = 0
    for i = 1, #s do
        local c = s:byte(i)
        if c == 32 then w = w + FW_B_SPACE else w = w + FW_B[c - 32] end
    end
    return w
end

function text(x, y, s)
    ioports.gpu.y = y
    for i = 1, #s do
        local c = s:byte(i)
        if c == 32 then
            x = x + FW_S_SPACE
        else
            ioports.gpu.region = FONTS + c
            ioports.gpu.x = x
            ioports.gpu.draw("draw")
            x = x + FW_S[c - 32]
        end
    end
    return x
end

function bigtext(x, y, s)
    ioports.gpu.y = y
    for i = 1, #s do
        local c = s:byte(i)
        if c == 32 then
            x = x + FW_B_SPACE
        else
            ioports.gpu.region = FONTB + c
            ioports.gpu.x = x
            ioports.gpu.draw("draw")
            x = x + FW_B[c - 32]
        end
    end
    return x
end

function textc(x, y, s)    text(x - width(s) // 2, y, s) end
function textr(x, y, s)    text(x - width(s), y, s) end
function bigtextc(x, y, s) bigtext(x - bigwidth(s) // 2, y, s) end

-- numbers without making a string (nothing allocates during a song): right-aligned at x
function numr(x, y, n)
    if n < 0 then
        numr(x, y, -n)
        return
    end
    local w = FW_S[16]                  -- the width of "0": digits sit in equal columns
    ioports.gpu.y = y
    repeat
        x = x - w
        ioports.gpu.region = FONTS + 48 + n % 10
        ioports.gpu.x = x
        ioports.gpu.draw("draw")
        n = n // 10
    until n == 0
end

function digits(n)
    local d = 1
    while n > 9 do n = n // 10; d = d + 1 end
    return d
end

-- left-aligned, digits at their own width; returns where it ends
function numl(x, y, n)
    local unit = 1
    while n // unit > 9 do unit = unit * 10 end
    ioports.gpu.y = y
    repeat
        local c = 48 + n // unit % 10
        ioports.gpu.region = FONTS + c
        ioports.gpu.x = x
        ioports.gpu.draw("draw")
        x = x + FW_S[c - 32]
        unit = unit // 10
    until unit == 0
    return x
end

-- big outlined digits (30 px cells), centered at x; zoom z in 1/256
function bignum(x, y, n, z)
    local step = 26 * z // 256
    x = x + step * (digits(n) - 1) // 2
    repeat
        putz(BIGNUM + n % 10, x, y, z, z)
        x = x - step
        n = n // 10
    until n == 0
end

-- seven digits with leading zeros dimmed, right-aligned big font: the score
function score7(x, y, n, c)
    local w = FW_B[16]
    for i = 1, 7 do
        x = x - w
        if n == 0 and i > 1 then tint(fade(c, 70)) else tint(c) end
        put(FONTB + 48 + n % 10, x, y)
        n = n // 10
    end
end
