"""mml.py: reads a V32SYNTH .tone file (format 1) into note events, for the chart and check tools.

Times are kept exactly, as fractions of a quarter note, next to the frame the v32 tools round them to
(frame = round(beats * 3600 / tempo)), so a step chart made from them lands on the note that is heard.
"""
import re
from fractions import Fraction as F

SEMI = {'c': 0, 'd': 2, 'e': 4, 'f': 5, 'g': 7, 'a': 9, 'b': 11}


class ToneError(Exception):
    pass


class Note:
    __slots__ = ('beat', 'dur', 'note', 'inst', 'vol', 'ch')

    def __init__(s, beat, dur, note, inst, vol, ch):
        s.beat, s.dur, s.note, s.inst, s.vol, s.ch = beat, dur, note, inst, vol, ch


class Song:
    def __init__(s, name, kind, loop, tempo):
        s.name, s.kind, s.loop, s.tempo = name, kind, loop, tempo
        s.lines, s.notes, s.length = {}, [], {}


def _expand(text, where):
    """Write out [ ... ]N repeats."""
    while '[' in text:
        m = re.search(r'\[([^\[\]]*)\]\s*(\d*)', text)
        if not m:
            raise ToneError(where + ': [ without ]')
        text = text[:m.start()] + (' ' + m.group(1) + ' ') * int(m.group(2) or 2) + ' ' + text[m.end():]
    if ']' in text:
        raise ToneError(where + ': ] without [')
    return text


TOK = re.compile(r'\s+|\||(?P<inst>@\w+)|(?P<mode>M[NLSFB])|(?P<num>n)(?P<nn>\d+)(?:,(?P<nl>\d+)(?P<nd>\.*))?'
                 r'|(?P<note>[a-grp])(?P<acc>[+#-]?)(?P<len>\d*)(?P<dots>\.*)'
                 r'|(?P<cmd>[lovqtk])(?P<arg>-?\d+)(?P<ld>\.*)|(?P<oct>[<>])|(?P<tie>&)'
                 r'|\^(?P<ext>\d+)(?P<ed>\.*)|(?P<loop>\$)')


def _len(n, dots, default):
    if not n:
        return default * (2 - F(1, 2 ** len(dots))) if dots else default
    d = F(4, int(n))
    return d * (2 - F(1, 2 ** len(dots)))


def _channel(song, ch, text, where):
    text = _expand(text, where)
    t, octv, dl, vol, trans, inst, tie = F(0), 4, F(1), 15, 0, None, False
    last, pos, out = None, 0, []
    while pos < len(text):
        m = TOK.match(text, pos)
        if not m:
            raise ToneError('%s: cannot read "%s"' % (where, text[pos:pos + 12]))
        pos = m.end()
        g = m.groupdict()
        if g['inst']:
            inst = g['inst'][1:]
        elif g['num'] or g['note']:
            if g['num']:
                d = _len(g['nl'], g['nd'] or '', dl)
                note = int(g['nn']) or None
            else:
                d = _len(g['len'], g['dots'], dl)
                note = None
                if g['note'] not in 'rp':
                    note = 12 * (octv + 1) + SEMI[g['note']] + {'': 0, '+': 1, '#': 1, '-': -1}[g['acc']] + trans
            if note is None:
                last = None
            elif tie and last and last.note == note:
                last.dur += d
            else:
                last = Note(t, d, note, inst, vol, ch)
                out.append(last)
            tie = False
            t += d
        elif g['cmd']:
            c, a = g['cmd'], int(g['arg'])
            if c == 'l':
                dl = _len(str(a), g['ld'], dl)
            elif c == 'o':
                octv = a
            elif c == 'v':
                vol = a
            elif c == 'k':
                trans = a
            elif c == 't':
                raise ToneError(where + ': t (tempo change) is not supported in a game song')
        elif g['oct']:
            octv += 1 if g['oct'] == '>' else -1
        elif g['tie']:
            tie = True
        elif g['ext']:
            d = _len(g['ext'], g['ed'], dl)
            if last:
                last.dur += d
            t += d
    song.notes += out
    song.length[ch] = t


def load(path):
    """-> (songs by name, instruments by name, '# key: value' comments)"""
    songs, insts, meta, cur, tempo = {}, {}, {}, None, 120
    for no, raw in enumerate(open(path, encoding='utf-8'), 1):
        m = re.match(r'#\s*(\w+):\s*(.*?)\s*$', raw)
        if m:
            meta[m.group(1).lower()] = m.group(2)
        if raw.lstrip().startswith('#'):
            continue
        line = re.split(r';|//', raw)[0].strip()
        if not line:
            continue
        where = '%s:%d' % (path, no)
        w = line.split()
        if cur:
            if line == 'end':
                for ch, text in sorted(cur.lines.items()):
                    _channel(cur, ch, text, '%s: song %s channel %d' % (path, cur.name, ch))
                cur.notes.sort(key=lambda n: (n.beat, n.ch))
                cur = None
                continue
            m = re.match(r'([1-8A-H]):(.*)$', line)
            if not m:
                raise ToneError(where + ': expected "1:" .. "8:" or "end"')
            ch = '12345678'.find(m.group(1)) + 1 or 'ABCDEFGH'.find(m.group(1)) + 1
            cur.lines[ch] = cur.lines.get(ch, '') + ' ' + m.group(2)
        elif w[0] == 'tempo':
            tempo = int(w[1])
        elif w[0] == 'instrument':
            insts[w[1]] = dict(p.split('=', 1) for p in w[2:])
        elif w[0] in ('song', 'sfx'):
            tp = [int(x[6:]) for x in w if x.startswith('tempo=')]
            cur = songs[w[1]] = Song(w[1], w[0], 'loop' in w[2:], tp[0] if tp else tempo)
        else:
            raise ToneError(where + ': unknown line "%s"' % w[0])
    return songs, insts, meta
