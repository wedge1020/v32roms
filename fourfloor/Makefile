# FOUR ON THE FLOOR - build
#
#   make              bin/fourfloor.v32 through v32opt (the release build)
#   make OPT=0        without v32opt
#   make debug        symbols and source lines for v32sim (implies OPT=0)
#   make charts       write songs/NAME.sm for songs that have none yet (never overwrites an edited chart)
#   make check        check every song; make wav renders songs/NAME.wav for a chart editor
#
# Needs v32lua (20261217-dev or newer, for --#tone), an assembler (assemble or v32as), png2vircon, packrom, python3.
# Tools come from the PATH, or:  make V32LUA=../v32lua/bin/v32lua ASSEMBLER=v32as

GAME      := fourfloor
V32LUA    ?= v32lua
V32OPT    ?= v32opt
ASSEMBLER ?= assemble
PACKROM   ?= packrom
PNG2V     ?= png2vircon
V32TONE   ?= v32tone
PYTHON    ?= python3
OPT       ?= 3
OPTFLAGS  ?= -L lua -fint-assume-no-tag-wrap
LUAFLAGS  ?=

SONGS  := $(shell sed -n 's/^\([a-z0-9_]\{1,\}\).*/\1/p' songs/setlist.txt)
TONES  := $(SONGS:%=songs/%.tone) songs/ui.tone
CHARTS := $(SONGS:%=songs/%.sm)

all: bin/$(GAME).v32

src/songs.lua: songs/setlist.txt $(TONES) $(CHARTS) tools/mkcharts.py tools/mml.py
	$(PYTHON) tools/mkcharts.py

songs/%.sm: | songs/%.tone
	$(PYTHON) tools/autochart.py $*

obj/$(GAME).asm: $(GAME).lua $(wildcard src/*.lua) src/songs.lua $(TONES)
	@mkdir -p obj bin
	$(V32LUA) --no-build-scripts $(LUAFLAGS) -o $@ $(GAME).lua

# v32opt writes over a copy, so the cartridge XML and the sounds v32lua wrote beside the .asm serve both builds
obj/$(GAME).vbin: obj/$(GAME).asm
ifeq ($(OPT),0)
	$(ASSEMBLER) -o $@ $<
else
	$(V32OPT) -O$(OPT) $(OPTFLAGS) -o obj/$(GAME)Opt.asm $<
	$(ASSEMBLER) -o $@ obj/$(GAME)Opt.asm
endif

obj/%.vtex: assets/%.png
	@mkdir -p obj
	$(PNG2V) $< -o $@

bin/$(GAME).v32: obj/$(GAME).vbin obj/sheet.vtex obj/dancers.vtex
	$(PACKROM) obj/$(GAME).xml -o $@

debug:
	$(MAKE) clean
	$(MAKE) OPT=0 LUAFLAGS=-g ASSEMBLER="v32as -g"

charts: $(CHARTS)

check:
	$(PYTHON) tools/songcheck.py $(SONGS:%=songs/%.tone)

wav: $(SONGS:%=songs/%.wav)
songs/%.wav: songs/%.tone
	$(V32TONE) render $< main $@

# the sprite sheet is committed; this redraws it (Pillow, numpy)
art:
	$(PYTHON) tools/make_art.py

clean:
	rm -f obj/* bin/*.v32

.PHONY: all debug charts check wav art clean
.SECONDARY:
