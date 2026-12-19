#!/usr/bin/env python3
"""autochart.py [--force] [NAME...]: write step charts songs/NAME.sm from the notes of songs/NAME.tone.

The output is an ordinary StepMania .sm file (dance-single, four difficulties), meant to be opened in a chart editor
(ArrowVortex, StepMania) and improved by hand; tools/mkcharts.py turns whatever is there into the game's data.
An existing .sm is left alone unless --force is given, so hand edits are safe.

How it works: every 1/16 (or 1/12) row gets a score from the notes that start there (the lead counts most, then the
drums, then the bass) and from its place in the bar; each difficulty keeps the best rows its speed limits allow. Then a
shortest-path search over where both feet stand picks the arrows: feet alternate, the arrows follow the melody up and
down, no crossovers on the easier charts, long lead notes become holds, accents become jumps.
"""
import os, sys
from fractions import Fraction as F
import mml

R = 24                      # rows per beat, as in mkcharts.py
DIFFS = [                   # name, .sm name, notes/s, shortest gap s, rows allowed, jumps/bar, jump gap s, hold from (beats), taps in holds, crossover cost
    ('EASY',   'Beginner',  1.5, 0.40, 24, 0, 9.0, 2.0, False, 999),
    ('MEDIUM', 'Easy',      2.8, 0.20, 12, 1, 0.42, 1.5, False, 999),
    ('HARD',   'Medium',    4.6, 0.100, 1, 1, 0.30, 1.5, True, 9),
    ('EXPERT', 'Hard',      7.6, 0.080, 1, 2, 0.24, 1.5, True, 4),
]
LEAD, HARM, ARP, BASS, KICK, SNARE, HAT, FX = 1, 2, 3, 4, 5, 6, 7, 8


class Ev:
    def __init__(s, row, pitch, hold):
        s.row, s.pitch, s.hold, s.jump, s.inhold, s.lanes = row, pitch, hold, False, False, ()


def select(song, d):
    name, _, rate, gap_s, allowed, maxj, jgap_s, hold_b, inhold, _ = d
    spb = 60.0 / song.tempo
    by = {}
    for n in song.notes:
        row = n.beat * R
        if row.denominator == 1:
            by.setdefault(int(row), {}).setdefault(n.ch, n)
    bars = int(max(song.length.values()) // 4)
    gap = gap_s / spb * R
    leadrows = sorted(r for r in by if LEAD in by[r])

    def lead_near(row, beats):
        return any(abs(r - row) < beats * R for r in leadrows)

    rows = []
    for row, at in by.items():
        if row % allowed:
            continue
        s = 0.0
        lead = LEAD in at
        if lead:
            s += 4 + min(2.0, float(at[LEAD].dur))
        s += 1.0 * (KICK in at) + 1.6 * (SNARE in at) + 0.8 * (BASS in at) + 0.6 * (HARM in at) + 0.9 * (FX in at)
        s += 2.0 if row % R == 0 else 1.0 if row % (R // 2) == 0 else 0.0
        s += 1.0 if row % (4 * R) == 0 else 0.0
        if not lead and lead_near(row, 1):
            s -= {'EASY': 2.5, 'MEDIUM': 2.2, 'HARD': 1.0, 'EXPERT': 0.0}[name]      # let the lead breathe
        if not lead and row % (R // 2) and not ({KICK, SNARE, FX, BASS} & set(at)):
            if name != 'EXPERT' or ARP not in at:
                continue                                 # an off 1/16 needs a real hit
            s += 0.8
        if s >= {'EASY': 3.4, 'MEDIUM': 3.4, 'HARD': 2.7, 'EXPERT': 1.6}[name]:
            rows.append((row, s))
    chosen = []
    for bar in range(bars):
        here = sorted((x for x in rows if bar * 4 * R <= x[0] < (bar + 1) * 4 * R), key=lambda x: (-x[1], x[0]))
        budget = max(2, round(rate * 4 * spb))
        if bar == 0 and name == 'EASY':
            budget = 2
        took = 0
        for row, s in here:
            if took >= budget:
                break
            if all(abs(row - c) >= gap - 1e-6 for c in chosen[-40:]):
                chosen.append(row)
                took += 1
        chosen.sort()
    evs, pitch = [], 64
    for row in chosen:
        at = by[row]
        src = at.get(LEAD) or at.get(HARM) or at.get(BASS)
        if src:
            pitch = src.note
        hold = 0
        if LEAD in at and at[LEAD].dur >= hold_b:
            hold = int(at[LEAD].dur * R) - R // 2
        evs.append(Ev(row, pitch, hold))
    end = bars * 4 * R
    for i, e in enumerate(evs):                          # holds end before they get in the way
        if e.hold:
            nxt = evs[i + 1].row if i + 1 < len(evs) else end
            if not inhold or any(x.row - e.row < R / 2 for x in evs[i + 1:i + 2]):
                e.hold = min(e.hold, nxt - e.row - R // 2)
            nh = next((x.row for x in evs[i + 1:] if x.hold), end)
            e.hold = min(e.hold, nh - e.row - R // 2)
            if e.hold < R:
                e.hold = 0
    for i, e in enumerate(evs):
        e.inhold = any(h.hold and h.row < e.row <= h.row + h.hold for h in evs[max(0, i - 24):i])
        if e.inhold:
            e.hold = 0
    def hold_jumps():                                    # both feet are busy in a held jump: it ends before the next arrow
        for i, e in enumerate(evs):
            if e.jump and e.hold and i + 1 < len(evs):
                e.hold = min(e.hold, evs[i + 1].row - e.row - R // 2)
                if e.hold < R:
                    e.hold = 0
        for i, e in enumerate(evs):
            e.inhold = any(h.hold and h.row < e.row <= h.row + h.hold for h in evs[max(0, i - 40):i])

    if maxj:
        jg = jgap_s / spb * R
        for bar in range(bars):
            cand = []
            for i, e in enumerate(evs):
                if e.row // (4 * R) != bar or e.row % R or e.inhold:
                    continue
                at = by[e.row]
                prev = e.row - evs[i - 1].row if i else 999
                nxt = evs[i + 1].row - e.row if i + 1 < len(evs) else 999
                if min(prev, nxt) < jg:
                    continue
                a = 2.0 * (FX in at) + 1.5 * (SNARE in at) + 1.0 * (LEAD in at) + 1.0 * (KICK in at) + (1.5 if e.row % (16 * R) == 0 else 0)
                a += min(2.0, float(at[LEAD].dur)) if LEAD in at else 0
                if a >= (4.2 if name == 'MEDIUM' else 3.4):
                    cand.append((-a, e.row, e))
            for _, _, e in sorted(cand, key=lambda x: x[:2])[:maxj]:
                e.jump = True
        if evs:
            evs[-1].jump = not evs[-1].inhold
        hold_jumps()
    return evs


PAIRS = {(0, 3): 0.0, (0, 2): 0.7, (0, 1): 0.7, (2, 3): 0.7, (1, 3): 0.7, (1, 2): 1.2}


def feet(evs, cross):
    """Viterbi over (left foot lane, right foot lane, last foot, locked foot)."""
    states = {(0, 3, None, None): (0.0, None)}
    trail = []
    prev = None
    for i, e in enumerate(evs):
        gap = (e.row - prev.row) / R if prev else 9
        flip = -1 if (e.row // (32 * R)) % 2 else 1      # mirror the contour every 8 bars, so repeats are not copies
        d = 0 if prev is None or e.pitch == prev.pitch else flip * (1 if e.pitch > prev.pitch else -1)
        new = {}

        def put(st, cost, frm, lanes):
            if st not in new or cost < new[st][0] - 1e-9:
                new[st] = (cost, (frm, lanes))
        for st, (c, _) in sorted(states.items(), key=lambda x: (x[1][0], str(x[0]))):
            lf, rf, last, lock = st
            if not e.inhold:
                lock = None
            if e.jump:
                for (a, b), jc in PAIRS.items():
                    if prev and prev.jump and (a, b) == (lf, rf):
                        jc += 0.6
                    put((a, b, None, None), c + jc + 0.3 * (a != lf) + 0.3 * (b != rf), st, (a, b))
                continue
            for foot in (0, 1):
                if lock == foot:
                    continue
                cur, other = (lf, rf) if foot == 0 else (rf, lf)
                for lane in range(4):
                    if lane == other:
                        continue
                    n = (lane, other) if foot == 0 else (other, lane)
                    if n == (3, 0):
                        continue
                    k = c + (cross if n[0] == 3 or n[1] == 0 else 0)
                    if last == foot and lock is None:
                        if lane == cur:
                            k += 0.6 if gap >= 1 else 2.2 if gap >= 0.5 else 25
                        else:
                            k += 1.5 if gap >= 1 else 8 if gap >= 0.5 else 60
                    elif lane != cur:
                        k += 0.15
                    ref = (lf, rf)[last] if last is not None else None
                    if ref is not None:
                        m = lane - ref
                        k += 1.5 * (d == 0 and m != 0) + 3.0 * (d != 0 and m == 0) + 1.0 * (d * m < 0)
                    put((n[0], n[1], foot, foot if e.hold else lock), k, st, (lane,))
        # keep the back pointers
        trail.append({s: v[1] for s, v in new.items()})
        states = {s: (v[0], None) for s, v in new.items()}
        prev = e
    if not evs:
        return
    st = min(states, key=lambda s: (states[s][0], str(s)))
    for e, t in zip(reversed(evs), reversed(trail)):
        st, e.lanes = t[st]


def meter(evs, tempo):
    """1..12 from the average and the busiest two bars."""
    if not evs:
        return 1
    bar = 240.0 / tempo
    dens = {}
    for e in evs:
        dens[e.row // (4 * R)] = dens.get(e.row // (4 * R), 0) + (1.5 if e.jump else 1)
    avg = sum(dens.values()) / (len(dens) * bar)
    top = max(dens.get(b, 0) + dens.get(b + 1, 0) for b in dens) / (2 * bar)
    return max(1, min(12, round(0.4 + 0.95 * avg + 0.5 * top)))


def to_sm(evs, bars):
    grid = {}
    for e in evs:
        for k, lane in enumerate(e.lanes):
            hold = e.hold
            grid[(e.row, lane)] = '2' if hold else '1'
            if hold:
                grid[(e.row + hold, lane)] = '3'
    out = []
    for bar in range(bars):
        rows = sorted({r - bar * 4 * R for (r, _) in grid if bar * 4 * R <= r < (bar + 1) * 4 * R})
        n = next(x for x in (4, 8, 12, 16, 24, 32, 48, 96) if all(r % (4 * R // x) == 0 for r in rows))
        out.append('\n'.join(''.join(grid.get((bar * 4 * R + i * (4 * R // n), l), '0') for l in range(4)) for i in range(n)))
    return '\n,\n'.join(out)


def main():
    args = [a for a in sys.argv[1:] if a != '--force']
    force = '--force' in sys.argv
    names = args or [l.split()[0] for l in open('songs/setlist.txt') if l.strip() and l[0] != '#']
    for name in names:
        out = 'songs/%s.sm' % name
        if os.path.exists(out) and not force:
            print('%s: exists, left alone (--force rewrites it)' % out)
            continue
        songs, _, meta = mml.load('songs/%s.tone' % name)
        song = songs['main']
        bars = int(max(song.length.values()) // 4)
        head = ('#TITLE:%s;\n#ARTIST:%s;\n#GENRE:%s;\n#CREDIT:tools/autochart.py;\n#MUSIC:%s.wav;\n#OFFSET:0.000;\n#BPMS:0.000=%d.000;\n#STOPS:;\n'
                % (meta['title'], meta['artist'], meta['genre'], name, song.tempo))
        info, last = [], 0
        for d in DIFFS:
            evs = select(song, d)
            feet(evs, d[9])
            m = max(meter(evs, song.tempo), last + 1)
            last = m
            head += ('\n//---- %s ----\n#NOTES:\n     dance-single:\n     %s:\n     %s:\n     %d:\n     0,0,0,0,0:\n%s\n;\n'
                     % (d[0], 'autochart', d[1], m, to_sm(evs, bars)))
            info.append('%s %d: %d steps %d jumps %d holds' % (d[0], m, len(evs), sum(e.jump for e in evs), sum(e.hold > 0 for e in evs)))
        open(out, 'w').write(head)
        print('%s: %s' % (out, ' | '.join(info)))


if __name__ == '__main__':
    main()
