"""Render the studio video for an episode with Hedra Character-3, then cut it together.

  python3 hedra.py ep1.json            real render (needs HEDRA_API_KEY in the environment)
  python3 hedra.py ep1.json --dry      no API calls: each shot is its still image, to test the cut

Shots (images in studio/shots/):
  wide.png   JC and Hau at the First Served desk        chapter openers and pauses
  jc.png     JC close-up, seated at the desk            every JC line
  hau.png    Hau close-up, seated at the desk           every Hau line
Missing shots fall back to the plain portraits (studio/jc.webp, hau.webp).

Each line is cut from that host's own track (work/jc.wav, work/hau.wav, written by
build.py) and rendered once. Clips are cached in work/clips by a hash of image +
audio + prompt, so a re-run only pays for lines that changed.

Output: <episode>.mp4 (720p, 16:9) and "video" added to <episode>.json. The app plays
the video in place of the illustrated hosts, with the same captions and cards.
"""
import argparse, hashlib, json, os, subprocess, sys, time
import numpy as np, soundfile as sf

API = 'https://api.hedra.com/web-app/public'
PROMPT = {
    'jc': 'Podcast host talking to his co-host across a studio desk. Relaxed, warm, natural blinking, '
          'small head movements and occasional hand gestures. Camera stays still.',
    'hau': 'Podcast host talking to his co-host across a studio desk. Calm, thoughtful, natural blinking, '
           'small head movements and occasional hand gestures. Camera stays still.',
}
W, H, FPS = 1280, 720, 25
HERE = os.path.dirname(os.path.abspath(__file__))


def sh(*a):
    subprocess.run(a, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def shot(name):
    for p in (f'shots/{name}.png', f'shots/{name}.jpg', f'shots/{name}.webp', f'{name}.webp'):
        if os.path.exists(os.path.join(HERE, p)):
            return os.path.join(HERE, p)
    return None


class Hedra:
    def __init__(self, key):
        import requests
        self.s = requests.Session()
        self.s.headers['X-API-Key'] = key
        models = self.get('/models')
        pick = [m for m in models if 'character' in (m.get('name', '') + m.get('id', '')).lower()
                and 'audio' in json.dumps(m).lower()] or [m for m in models if m.get('type') == 'video']
        if not pick:
            sys.exit('No Character model on this Hedra account: check the plan includes API access.')
        self.model = pick[0]['id']
        print('Hedra model:', pick[0].get('name', self.model))

    def get(self, p):
        r = self.s.get(API + p, timeout=60)
        r.raise_for_status()
        return r.json()

    def post(self, p, **kw):
        r = self.s.post(API + p, timeout=300, **kw)
        if r.status_code >= 400:
            sys.exit(f'Hedra {p} failed ({r.status_code}): {r.text[:300]}')
        return r.json() if r.content else {}

    def asset(self, path, kind):
        a = self.post('/assets', json={'name': os.path.basename(path), 'type': kind})
        with open(path, 'rb') as f:
            self.post(f"/assets/{a['id']}/upload", files={'file': f})
        return a['id']

    def render(self, image, audio, prompt, out):
        body = {'type': 'video', 'ai_model_id': self.model,
                'start_keyframe_id': self.asset(image, 'image'), 'audio_id': self.asset(audio, 'audio'),
                'generated_video_inputs': {'text_prompt': prompt, 'resolution': '720p', 'aspect_ratio': '16:9'}}
        g = self.post('/generations', json=body)
        gid = g['id']
        while True:
            st = self.get(f'/generations/{gid}/status')
            if st.get('status') == 'complete':
                break
            if st.get('status') == 'error':
                sys.exit(f"Hedra render failed: {st.get('error_message', st)}")
            time.sleep(6)
        url = st.get('url') or st.get('download_url')
        if not url and st.get('asset_id'):
            url = self.get(f"/assets?type=video&ids={st['asset_id']}")[0]['asset']['url']
        import requests
        with requests.get(url, stream=True, timeout=600) as r:
            r.raise_for_status()
            with open(out, 'wb') as f:
                for c in r.iter_content(1 << 16):
                    f.write(c)


def still(image, dur, out):
    """A shot that holds on a still with a slow push-in (pauses, wide shots, dry runs)."""
    n = max(1, int(round(dur * FPS)))
    sh('ffmpeg', '-y', '-loop', '1', '-i', image, '-t', f'{dur:.3f}', '-vf',
       f"scale={W*2}:{H*2}:force_original_aspect_ratio=increase,crop={W*2}:{H*2},"
       f"zoompan=z='1+0.03*on/{n}':d={n}:s={W}x{H}:fps={FPS},format=yuv420p",
       '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '24', out)


def fit(src, dur, out):
    """Normalise a rendered clip to 1280x720, 25 fps, exactly dur seconds, no audio."""
    sh('ffmpeg', '-y', '-i', src, '-t', f'{dur:.3f}', '-vf',
       f'scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},tpad=stop_mode=clone:stop_duration=2,format=yuv420p',
       '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '22', '-t', f'{dur:.3f}', out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('episode')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    ep_path = os.path.abspath(a.episode)
    ep = json.load(open(ep_path))
    work = os.path.join(HERE, 'work')
    clips = os.path.join(work, 'clips')
    os.makedirs(clips, exist_ok=True)
    tracks = {w: sf.read(next(p for p in (os.path.join(work, w + e) for e in ('.flac', '.wav')) if os.path.exists(p)), dtype='float32') for w in ('jc', 'hau')}
    sr = tracks['jc'][1]
    hd = None if a.dry else Hedra(os.environ.get('HEDRA_API_KEY') or sys.exit('Set HEDRA_API_KEY (a GitHub secret in the workflow).'))
    wide = shot('wide') or shot('jc')
    # timeline: lines become close-ups; gaps and chapter openers hold on the wide shot
    segs, t = [], 0.0
    for i, ln in enumerate(ep['lines']):
        s0, e0 = ln['start'], max(ln['end'], ln['start'] + 0.5)
        nxt = ep['lines'][i + 1]['start'] if i + 1 < len(ep['lines']) else ep['dur']
        e1 = min(max(e0 + 0.15, e0), nxt)  # hold the speaker a beat after they finish
        if s0 - t > 0.05:
            segs.append(('wide', t, s0, None))
        segs.append((ln['w'], s0, e1, ln))
        t = e1
    if ep['dur'] - t > 0.05:
        segs.append(('wide', t, ep['dur'], None))
    spent = 0.0
    parts = []
    for k, (who, s0, e0, ln) in enumerate(segs):
        dur = e0 - s0
        out = os.path.join(clips, f'part{k:03d}.mp4')
        img = wide if who == 'wide' else (shot(who) or wide)
        if who == 'wide' or a.dry:
            still(img, dur, out)
        else:
            cut = os.path.join(clips, f'line{k:03d}.wav')
            sf.write(cut, tracks[who][0][int(s0 * sr):int(e0 * sr)], sr)
            hsh = hashlib.sha1(open(img, 'rb').read() + open(cut, 'rb').read() + PROMPT[who].encode()).hexdigest()[:16]
            raw = os.path.join(clips, f'hedra-{hsh}.mp4')
            if not os.path.exists(raw):
                print(f'Rendering line {k} ({who}, {dur:.1f}s)…', flush=True)
                hd.render(img, cut, PROMPT[who], raw)
                spent += dur
            fit(raw, dur, out)
        parts.append(out)
    lst = os.path.join(clips, 'list.txt')
    open(lst, 'w').write(''.join(f"file '{p}'\n" for p in parts))
    base = os.path.splitext(ep_path)[0]
    mix = os.path.join(os.path.dirname(ep_path), ep['audio'])
    sh('ffmpeg', '-y', '-f', 'concat', '-safe', '0', '-i', lst, '-i', mix, '-map', '0:v', '-map', '1:a',
       '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '23', '-movflags', '+faststart', '-c:a', 'aac', '-b:a', '96k',
       '-shortest', base + '.mp4')
    ep['video'] = os.path.basename(base) + '.mp4'
    json.dump(ep, open(ep_path, 'w'), ensure_ascii=False, separators=(',', ':'))
    print(f"{ep['video']}: {ep['dur']:.0f}s, {len(segs)} shots" + ('' if a.dry else f', {spent:.0f}s newly rendered (~{spent*6:.0f} credits)'))


if __name__ == '__main__':
    main()
