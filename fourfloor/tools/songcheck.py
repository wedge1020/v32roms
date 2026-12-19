#!/usr/bin/env python3
"""songcheck.py FILE.tone...: does a song fit the game?  (python3 tools/songcheck.py songs/*.tone)

Checks: songs "main" (no loop) and "preview" (loop); every channel of a song the same whole number of 4/4 bars;
notes on the 1/16 grid (1/12 when the header says "# grid: 12"); the mix inside the SPU's range (v32tone check).
Reports: notes outside the "# key:", and clashes (two pitched channels a semitone apart on a beat).
"""
import subprocess, sys, os, shutil
from fractions import Fraction as F
import mml

SCALES = {'major': (0, 2, 4, 5, 7, 9, 11), 'minor': (0, 2, 3, 5, 7, 8, 10), 'harmonic': (0, 2, 3, 5, 7, 8, 10, 11),
          'dorian': (0, 2, 3, 5, 7, 9, 10), 'mixolydian': (0, 2, 4, 5, 7, 9, 10), 'phrygian': (0, 1, 3, 5, 7, 8, 10)}
NAMES = ['c', 'c+', 'd', 'd+', 'e', 'f', 'f+', 'g', 'g+', 'a', 'a+', 'b']


def nm(n):
    return 'o%d%s' % (n // 12 - 1, NAMES[n % 12])


def at(b):
    return 'bar %d beat %.4g' % (int(b // 4) + 1, float(b % 4) + 1)


def check(path):
    bad, info = [], []
    songs, insts, meta = mml.load(path)
    for k in ('title', 'artist', 'key', 'genre'):
        if k not in meta:
            bad.append('no "# %s:" header line' % k)
    grid = int(meta.get('grid', '16'))
    root, scale = None, None
    if 'key' in meta:
        w = meta['key'].lower().split()
        root = mml.SEMI[w[0][0]] + {'': 0, '+': 1, '#': 1, '-': -1}[w[0][1:]]
        scale = SCALES[w[1]]
    for want, loop in (('main', False), ('preview', True)):
        if want not in songs:
            bad.append('no "song %s"' % want)
        elif songs[want].loop != loop:
            bad.append('song %s must %sloop' % (want, '' if loop else 'not '))
    for s in songs.values():
        if s.kind != 'song':
            continue
        ls = set(s.length.values())
        if len(ls) != 1:
            bad.append('song %s: channels differ in length (in beats): %s' % (s.name, {c: float(x) for c, x in s.length.items()}))
        n = max(ls)
        if n % 4:
            bad.append('song %s: %s beats is not a whole number of bars' % (s.name, float(n)))
        off = [x for x in s.notes if (x.beat * F(grid, 4)).denominator != 1]
        if off:
            bad.append('song %s: %d notes off the 1/%d grid, first at %s ch %d' % (s.name, len(off), grid, at(off[0].beat), off[0].ch))
        info.append('song %-8s %3d bars  %5.1f s  %s BPM  notes per channel %s' % (
            s.name, n // 4, float(n) * 60 / s.tempo, s.tempo, {c: sum(1 for x in s.notes if x.ch == c) for c in s.lines}))
        none = [x for x in s.notes if x.inst not in insts]
        if none:
            bad.append('song %s: note without a known instrument at %s ch %d (%s)' % (s.name, at(none[0].beat), none[0].ch, none[0].inst))
            continue
        pitched = [x for x in s.notes if 'pitch' not in insts[x.inst] and insts[x.inst].get('wave') not in ('noise', 'pnoise')]
        if root is not None:
            out = [x for x in pitched if (x.note - root) % 12 not in scale]
            if out:
                info.append('  %d of %d notes outside %s (fine when meant): ' % (len(out), len(pitched), meta['key']) +
                            ', '.join('%s ch%d %s' % (at(x.beat), x.ch, nm(x.note)) for x in out[:10]))
        clash = []
        beat = F(0)
        while beat < n:
            on = [x for x in pitched if x.beat <= beat < x.beat + x.dur]
            for i, a in enumerate(on):
                for b in on[i + 1:]:
                    if (a.note - b.note) % 12 in (1, 11):
                        clash.append('%s: ch%d %s / ch%d %s' % (at(beat), a.ch, nm(a.note), b.ch, nm(b.note)))
            beat += 1
        if clash:
            info.append('  %d semitone clashes on beats (a few passing ones are fine): ' % len(clash) + '; '.join(clash[:12]))
    tool = os.environ.get('V32TONE') or shutil.which('v32tone')
    if tool:
        r = subprocess.run([tool, 'check', path], capture_output=True, text=True)
        text = (r.stdout + r.stderr).strip()
        info.append(text)
        if r.returncode or 'TOO LOUD' in text:
            bad.append('v32tone check failed (see above)')
    print('== ' + path)
    print('\n'.join(info))
    for b in bad:
        print('ERROR: ' + b)
    print('FAILED' if bad else 'OK')
    return not bad


if __name__ == '__main__':
    ok = True
    for p in sys.argv[1:]:
        try:
            ok = check(p) and ok
        except mml.ToneError as e:
            print('ERROR: %s\nFAILED' % e)
            ok = False
    sys.exit(0 if ok else 1)
