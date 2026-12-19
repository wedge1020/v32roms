-- heap.lua: the only place that frees memory. Everything a song needs (its unpacked charts) is made after heap_open() and
-- dropped in one step by heap_close(), a few instructions whatever the size, with no collector and no pauses.
-- Nothing made in between may be kept: play.lua clears its table references before it closes.

heap_mark = 0

function heap_open()  heap_mark = arena.mark() end
function heap_close() arena.release(heap_mark) end
