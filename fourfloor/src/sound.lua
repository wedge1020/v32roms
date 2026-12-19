-- sound.lua: the main loop's sound step, with separate music and effect volumes
--
-- V32SYNTH plays songs on channels 4..11 and effects on 12..15, and has one volume for both. The synth writes every channel's
-- volume once a frame, so this scales what it wrote, after it and before the frame ends. That is why the game has its own main()
-- loop and not game_loop(): there, the synth's step would come last.

opt_music = 10           -- 0..10
opt_sfx   = 10

blip_for  = 0

function sound_frame()
    __rawasm__("CALL __v32synth_frame")
    if opt_music < 10 or opt_sfx < 10 then
        for c = 4, 15 do
            local v = opt_music
            if c > 11 then v = opt_sfx end
            if v < 10 then
                ioports.spu.channel = c
                ioports.spu.chanvolume = ioports.spu.chanvolume * v * 0.1
            end
        end
    end
    end_blip()
end

-- a short beep at volume v (0..10) on a channel the synth leaves alone, so levels can be heard while everything is paused
function blip(v)
    ioports.spu.channel = 3
    ioports.spu.cmd("stop")
    ioports.spu.chansound = 0
    ioports.spu.chanvolume = v * 0.05
    ioports.spu.chanspeed = 1.5
    ioports.spu.cmd("play")
    blip_for = 7
end

function end_blip()
    if blip_for == 0 then return end
    blip_for = blip_for - 1
    if blip_for == 0 then
        ioports.spu.channel = 3
        ioports.spu.cmd("stop")
    end
end
