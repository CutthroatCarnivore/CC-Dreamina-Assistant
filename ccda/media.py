"""Looks at files with FFmpeg only: fingerprints, quality score, beat times."""
import sys, subprocess, json, hashlib, re, array, math

HIDE = {'creationflags': 0x08000000 | 0x00004000} if sys.platform == 'win32' else {}      # no console window, low priority
def run(cmd, **k): return subprocess.run([str(x) for x in cmd], capture_output=True, **HIDE, **k)
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()

def probe(c, p):
    r = run([c['ffprobe'], '-v', 'error', '-show_entries', 'stream=codec_type,width,height,avg_frame_rate:format=duration', '-of', 'json', str(p)])
    try: j = json.loads(r.stdout or b'{}')
    except ValueError: return None
    v = next((s for s in j.get('streams', []) if s['codec_type'] == 'video'), None); a = any(s['codec_type'] == 'audio' for s in j.get('streams', []))
    if not v and not a: return None
    n, d = (v['avg_frame_rate'].split('/') if v else ('0', '1')); return dict(w=v['width'] if v else 0, h=v['height'] if v else 0, fps=round(float(n) / float(d or 1), 2) if float(d or 1) else 0, dur=float(j.get('format', {}).get('duration') or 0), audio=a)

def dhash(c, p, t=0.0):
    r = run([c['ffmpeg'], '-v', 'error', *(['-ss', str(t)] if t else []), '-i', str(p), '-frames:v', '1', '-vf', 'scale=17:16:flags=area,format=gray', '-f', 'rawvideo', '-'])
    b = r.stdout
    if len(b) < 272: return None
    return f"{sum((b[y*17+x] > b[y*17+x+1]) << (y*16+x) for y in range(16) for x in range(16)):064x}"
def dist(a, b): return bin(int(a, 16) ^ int(b, 16)).count('1') if a and b else 256

def score(c, p, item, start_frame=None):
    """0-100 plus plain-language problems. Technical only: a person still judges the face and the acting."""
    i = probe(c, p); prob = []; s = 100
    if not i: return 0, dict(problems=['File will not open'], info=None)
    if item['kind'] == 'look':
        if i['w'] < 1600: s -= 35; prob.append(f"Small picture ({i['w']}x{i['h']})")
        if i['h'] and abs(i['w'] / i['h'] - 16 / 9) > .06: s -= 25; prob.append('Not 16:9')
        return max(0, s), dict(problems=prob, info=i)
    want = item['seconds']
    if min(i['w'], i['h']) < 700: s -= 35; prob.append(f"Below 720P ({i['w']}x{i['h']})")
    if i['h'] and abs(i['w'] / i['h'] - 16 / 9) > .06: s -= 20; prob.append('Not 16:9')
    if i['dur'] < want - .6: s -= 25; prob.append(f"Too short: {i['dur']:.1f}s, needs {want}s")
    e = run([c['ffmpeg'], '-hide_banner', '-i', str(p), '-vf', 'scale=640:-2,blackdetect=d=0.25:pix_th=0.08,freezedetect=n=0.002:d=0.7,scdet=t=14,blurdetect=block_pct=80,metadata=print:key=lavfi.blur', '-an', '-f', 'null', '-']).stderr.decode(errors='ignore')
    if 'Error while decoding' in e or 'Invalid data' in e: s -= 40; prob.append('Damaged frames')
    if re.search('black_start', e): s -= 20; prob.append('Black frames')
    fr = sum(float(x) for x in re.findall(r'freeze_duration: ([\d.]+)', e))
    if 'freeze_start' in e and not fr: fr = max(0, i['dur'] - float(re.findall(r'freeze_start: ([\d.]+)', e)[-1]))
    if fr: s -= min(30, 12 + 6 * fr); prob.append(f'Picture freezes for {fr:.1f}s')
    cuts = [float(x) for x in re.findall(r'lavfi\.scd\.time: ([\d.]+)', e) if float(x) > .15]
    if cuts: s -= min(24, 12 * len(cuts)); prob.append(f"{len(cuts)} unwanted cut{'s' * (len(cuts) > 1)} at " + ', '.join(f'{x:.1f}s' for x in cuts[:4]))
    bl = [float(x) for x in re.findall(r'lavfi\.blur=([\d.]+)', e)]
    if bl and sorted(bl)[len(bl) // 2] > 9: s -= 12; prob.append('Looks soft')
    m = None
    if start_frame:
        m = dist(dhash(c, p), dhash(c, start_frame))
        if m > 70: s -= 25; prob.append('First frame does not match the approved picture')
    return max(0, round(s)), dict(problems=prob, info=i, start_match=m)

def beats(c, audio, bpm=None):
    """Beat times from the song. Tempo comes from the plan when known, position is always measured."""
    r = run([c['ffmpeg'], '-v', 'error', '-i', str(audio), '-ac', '1', '-ar', '8000', '-af', 'lowpass=f=180', '-f', 's16le', '-']); x = array.array('h'); x.frombytes(r.stdout[:len(r.stdout) // 2 * 2]); hop = 80
    E = [math.log1p(sum(map(abs, x[i:i+hop])) / hop) for i in range(0, len(x) - hop, hop)]; O = [0] + [max(0, b - a) for a, b in zip(E, E[1:])]
    if len(O) < 400: return []
    m = sum(O) / len(O) or 1; O = [o / m for o in O]
    def ac(l): n = len(O) - l; return sum(O[i] * O[i + l] for i in range(0, n, 2)) / n
    if bpm: lo, hi = bpm * .97, bpm * 1.03
    else: lo, hi = 115, 230
    best = max((ac(l), l) for l in range(max(1, int(6000 / hi)), int(6000 / lo) + 2)); L = 6000 / bpm if bpm else best[1]
    # refine a constant tempo and phase over the whole track (his songs hold one BPM)
    def comb(p, ph): 
        s = 0.0; t = ph
        while t < len(O) - 1: k = int(t); s += max(O[k], O[k + 1], O[k - 1] if k else 0); t += p
        return s * p
    top = None; span = [L * (1 + d / 4000) for d in range(-24, 25)]
    for p in span:
        for ph in range(0, int(L) + 1, 2):
            v = comb(p, ph)
            if top is None or v > top[0]: top = (v, p, ph)
    _, p, ph = top; ph = max(((comb(p, ph + d), ph + d) for d in (-1, 0, 1) if ph + d >= 0))[1]; out = []; t = ph
    while t < len(O): out.append(round(t / 100, 3)); t += p
    return out
