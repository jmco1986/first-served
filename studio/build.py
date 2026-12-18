"""Build a First Served studio episode.

Input: a script in plain text (see ep1.txt):
  ## Chapter title
  JC: what JC says [card: Player Name]
  HAU: what Hau says [h2h: A vs B] [tip: Selection | 2 units | $3.10]

Two modes:
  mock      python3 build.py ep1.txt                      voices generated with Kokoro
  recorded  python3 build.py ep1.txt --jc jc.wav --hau hau.wav
            one track per host, same length, recorded together (Riverside, Zoom
            "separate audio per participant", or two phones started on a clap).
            Lines are matched in order to each host's speaking turns.

Output: <name>.mp3 (the mix) and <name>.json (chapters, lines with times,
cards, and a mouth envelope per host at 25 fps). The app needs nothing else.
"""
import json, re, subprocess, sys, os, argparse
import numpy as np, soundfile as sf

FPS, SR = 25, 24000
CUE = re.compile(r'\[(card|h2h|tip):\s*([^\]]+)\]')


def parse(path):
    title, chapters, lines = '', [], []
    for raw in open(path, encoding='utf-8'):
        s = raw.strip()
        if not s:
            continue
        if s.startswith('# '):
            title = s[2:].strip()
        elif s.startswith('## '):
            chapters.append({'t': s[3:].strip(), 'line': len(lines)})
        else:
            m = re.match(r'(JC|HAU)\s*:\s*(.+)', s, re.I)
            if not m:
                continue
            who, text = m.group(1).lower(), m.group(2)
            card = None
            for kind, body in CUE.findall(text):
                body = body.strip()
                if kind == 'card':
                    card = {'type': 'player', 'n': body}
                elif kind == 'h2h':
                    a, b = [x.strip() for x in re.split(r'\s+vs\s+', body, 1)]
                    card = {'type': 'h2h', 'a': a, 'b': b}
                else:
                    p = [x.strip() for x in body.split('|')]
                    card = {'type': 'tip', 'sel': p[0], 'u': p[1] if len(p) > 1 else '', 'price': p[2] if len(p) > 2 else ''}
            text = CUE.sub('', text).strip()
            lines.append({'w': who, 's': text, 'ch': max(0, len(chapters) - 1), **({'card': card} if card else {})})
    return title, chapters, lines


def envelope(x, n):
    hop = SR // FPS
    x = np.pad(x, (0, max(0, n * hop - len(x))))[: n * hop].reshape(n, hop)
    r = np.sqrt((x.astype(np.float64) ** 2).mean(1))
    ref = np.percentile(r[r > 1e-4], 95) if (r > 1e-4).any() else 1
    e = np.clip(r / (ref + 1e-9), 0, 1) ** 0.7
    e[e < 0.08] = 0
    return e


def tts(lines):
    from kokoro_onnx import Kokoro
    k = Kokoro(os.path.join(os.path.dirname(__file__), '../../tts/kokoro.onnx'), os.path.join(os.path.dirname(__file__), '../../tts/voices.bin'))
    voice = {'jc': ('am_michael', 1.06), 'hau': ('bm_george', 1.0)}
    out = []
    for ln in lines:
        v, sp = voice[ln['w']]
        a, sr = k.create(ln['s'].replace('$', ' dollars '), voice=v, speed=sp, lang='en-us')
        assert sr == SR
        out.append(a.astype(np.float32))
    return out


def build_mock(lines, chapters):
    clips = tts(lines)
    tracks = {'jc': [], 'hau': []}
    t = 0.4
    starts = {c['line'] for c in chapters}
    segs = []
    for i, (ln, a) in enumerate(zip(lines, clips)):
        if i and i in starts:
            t += 0.8
        segs.append((ln['w'], t, a))
        ln['start'], ln['end'] = round(t, 2), round(t + len(a) / SR, 2)
        t += len(a) / SR + 0.28
    n = int((t + 0.6) * SR)
    for w in tracks:
        tr = np.zeros(n, np.float32)
        for who, st, a in segs:
            if who == w:
                i0 = int(st * SR)
                tr[i0:i0 + len(a)] += a
        tracks[w] = tr
    return tracks


def build_recorded(lines, jc, hau):
    tracks = {}
    for w, p in (('jc', jc), ('hau', hau)):
        a, sr = sf.read(p, dtype='float32', always_2d=True)
        a = a.mean(1)
        if sr != SR:
            idx = np.arange(0, len(a), sr / SR)
            a = np.interp(idx, np.arange(len(a)), a).astype(np.float32)
        tracks[w] = a
    n = max(len(t) for t in tracks.values())
    for w in tracks:
        tracks[w] = np.pad(tracks[w], (0, n - len(tracks[w])))
    nf = n // (SR // FPS)
    # speaking turns: where one host is clearly louder than the other for a while
    e = {w: envelope(tracks[w], nf) for w in tracks}
    sm = {w: np.convolve(e[w], np.ones(12) / 12, 'same') for w in e}
    who = np.where(sm['jc'] > sm['hau'] * 1.3, 0, np.where(sm['hau'] > sm['jc'] * 1.3, 1, -1))
    act = np.maximum(sm['jc'], sm['hau']) > 0.06
    turns, cur, st = [], None, 0
    for f in range(nf + 1):
        w = who[f] if f < nf and act[f] else -1
        if w != cur:
            if cur is not None and cur >= 0 and f - st > FPS // 3:
                turns.append([('jc', 'hau')[cur], st / FPS, f / FPS])
            cur, st = w, f
    merged = []
    for tw in turns:
        if merged and merged[-1][0] == tw[0] and tw[1] - merged[-1][2] < 0.9:
            merged[-1][2] = tw[2]
        else:
            merged.append(tw)
    # match script lines to turns in order, splitting a turn when one host has back-to-back lines
    ti = 0
    for i, ln in enumerate(lines):
        while ti < len(merged) and merged[ti][0] != ln['w']:
            ti += 1
        if ti >= len(merged):
            ln['start'], ln['end'] = lines[i - 1]['end'], lines[i - 1]['end'] + 2
            continue
        run = 1
        while i + run < len(lines) and lines[i + run]['w'] == ln['w']:
            run += 1
        w0, s0, e0 = merged[ti]
        L = sum(len(lines[i + k]['s']) for k in range(run))
        off = sum(len(lines[j]['s']) for j in range(i, i) )
        ln['start'] = round(s0, 2)
        if run == 1:
            ln['end'] = round(e0, 2)
            ti += 1
        else:
            cut = s0 + (e0 - s0) * len(ln['s']) / L
            ln['end'] = round(cut, 2)
            merged[ti] = [w0, cut, e0]
    return tracks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('script')
    ap.add_argument('--jc')
    ap.add_argument('--hau')
    ap.add_argument('--out')
    a = ap.parse_args()
    title, chapters, lines = parse(a.script)
    tracks = build_recorded(lines, a.jc, a.hau) if a.jc and a.hau else build_mock(lines, chapters)
    n = len(tracks['jc'])
    nf = n // (SR // FPS)
    os.makedirs(os.path.join(os.path.dirname(os.path.abspath(a.script)), 'work'), exist_ok=True)
    for w in tracks:  # per-host tracks: hedra.py cuts each line's clip from these
        sf.write(os.path.join(os.path.dirname(os.path.abspath(a.script)), 'work', w + '.flac'), tracks[w], SR)
    mix = tracks['jc'] + tracks['hau']
    mix = mix / max(1e-6, np.abs(mix).max()) * 0.92
    base = a.out or os.path.splitext(a.script)[0]
    sf.write(base + '.wav', mix, SR)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-i', base + '.wav', '-c:a', 'libmp3lame', '-b:a', '64k', '-ac', '1', base + '.mp3'], check=True)
    os.remove(base + '.wav')
    env = {w: ''.join(str(min(9, int(v * 9.99))) for v in envelope(tracks[w], nf)) for w in tracks}
    for c in chapters:
        c['start'] = lines[c['line']]['start'] if c['line'] < len(lines) else 0
    ep = {'title': title, 'dur': round(n / SR, 2), 'fps': FPS, 'audio': os.path.basename(base) + '.mp3',
          'chapters': [{'t': c['t'], 'start': c['start']} for c in chapters], 'lines': lines, 'env': env}
    json.dump(ep, open(base + '.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f"{title}: {len(lines)} lines, {len(chapters)} chapters, {ep['dur']}s")


if __name__ == '__main__':
    main()
