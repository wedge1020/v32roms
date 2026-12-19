-- input.lua: two pads, four panels each
--
-- The console clears Up when Down is held, and Left when Right is (its D-pad cannot press both), but a dance needs any two
-- panels at once. So a panel has two buttons: its D-pad direction, and one of L B A R, which the console reads independently:
--     left = Left or L      down = Down or B      up = Up or A      right = Right or R
-- Map a dance mat's arrows to L B A R in the emulator. START starts and confirms; X (a mat's SELECT) is the second button.

panel_press = { false, false, false, false, false, false, false, false }     -- (pad - 1) * 4 + lane, lane 1..4
panel_held  = { false, false, false, false, false, false, false, false }
panel_count = { 0, 0, 0, 0, 0, 0, 0, 0 }            -- frames held, for menu auto-repeat
start_held  = { 0, 0 }
start_press = { false, false }
x_press     = { false, false }

function set_panel(i, a, b)
    panel_press[i] = a == 1 or b == 1
    panel_held[i]  = a > 0 or b > 0
    if b > a then a = b end
    panel_count[i] = a
end

function read_pads()
    for p = 1, 2 do
        ioports.inp.gamepad = p - 1
        local i = p * 4 - 3
        set_panel(i,     ioports.inp.left,  ioports.inp.L)
        set_panel(i + 1, ioports.inp.down,  ioports.inp.B)
        set_panel(i + 2, ioports.inp.up,    ioports.inp.A)
        set_panel(i + 3, ioports.inp.right, ioports.inp.R)
        local s = ioports.inp.START
        start_held[p]  = s
        start_press[p] = s == 1
        x_press[p]     = ioports.inp.X == 1
    end
end

-- menus: lane of pad p pressed now, or repeating while held
function menu(p, lane)
    local i = p * 4 - 4 + lane
    if panel_press[i] then return true end
    local n = panel_count[i]
    return n > 24 and n % 6 == 0
end

function any_start() return start_press[1] or start_press[2] end
