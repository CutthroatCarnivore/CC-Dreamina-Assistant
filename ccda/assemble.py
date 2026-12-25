"""Builds the finished video: 1920x1080, 24 fps, cuts on real beats, real/drawn flips, vertical cuts, captions. Only changed shots are rendered again."""
import sys, json, pathlib, hashlib, os, concurrent.futures as cf, subprocess, bisect
from . import media, watch, story
FPS = 24

def enc(c, draft=False):
    if c.get('encoder'): return c['encoder'].split()
    return ['-c:v', 'libx264', '-preset', 'veryfast' if draft else 'slow', '-crf', '24' if draft else '15', '-pix_fmt', 'yuv420p']

def fr(t): return round(t * FPS)

def timeline(sb, pick, beats):
    """[(start_frame, end_frame, source, in_point, flash)]. pick(shot, style) -> file or None."""
    out = []; missing = []; by = {s['id']: s for s in sb['shots']}
    for s in sb['shots']:
        src = by[s['reuse']] if s['reuse'] else s; a, b = fr(s['start']), fr(s['end']); st = list(src['styles'])
        F = {x: pick(src['key'], x) for x in st}; have = [x for x in st if F[x]]
        if not have: missing.append(s['id']); out.append((a, b, None, 0, False)); continue
        if s['reuse']: have = have[::-1]
        if len(have) == 1: out.append((a, b, F[have[0]], 0, s['kind'] == 'chorus')); continue
        g = [fr(x) for x in beats if a + 10 < fr(x) < b - 10]                       # flip styles on beats, both copies play in sync
        n = 1 if len(g) < 8 else 3; cut = [g[round((i + 1) * (len(g) - 1) / (n + 1))] for i in range(n)] if g else [(a + b) // 2]
        pts = [a] + sorted(set(cut)) + [b]
        for i, (x, y) in enumerate(zip(pts, pts[1:])): out.append((x, y, F[have[i % 2]], (x - a) / FPS, True))
    return out, missing

def seg(c, work, i, a, b, src, ip, flash, draft, size=(1920, 1080), label=''):
    n = b - a; w, h = size; key = hashlib.sha1(json.dumps([n, src, os.path.getmtime(src) if src else label, ip, flash, draft, size]).encode()).hexdigest()[:20]; out = work / f'{key}.mp4'
    if out.exists() and out.stat().st_size: return out, False
    tmp = work / f'.{key}.{os.getpid()}.mp4'
    if src:
        z = f",scale=w='trunc({w}*(1+0.05*max(0,1-n/6))/2)*2':h=-2:eval=frame,crop={w}:{h}" if flash else ''
        vf = f"fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}{z}" + (",fade=t=in:st=0:d=0.125:color=white" if flash else '') + f",tpad=stop_mode=clone:stop_duration=6,setsar=1"
        cmd = [c['ffmpeg'], '-v', 'error', '-y', '-ss', f'{ip:.4f}', '-i', src, '-an', '-vf', vf]
    else: cmd = [c['ffmpeg'], '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=0x15151b:s={w}x{h}:r={FPS}', '-an']
    r = media.run(([] if sys.platform == 'win32' else ['nice', '-n', '15']) + cmd + ['-frames:v', str(n), '-r', str(FPS), *enc(c, draft), str(tmp)])
    if r.returncode or not tmp.exists(): raise RuntimeError(f'Shot at {a / FPS:.1f}s failed: ' + r.stderr.decode(errors="ignore")[-400:])
    os.replace(tmp, out); return out, True

def build(c, sb, pick, audio, beats, out, draft=False, workers=None, clip=None, vertical=False):
    out = pathlib.Path(out); work = out.parent / '.segments'; work.mkdir(parents=True, exist_ok=True); T, missing = timeline(sb, pick, beats); size = (1080, 1920) if vertical else (1920, 1080)
    if draft: size = (608, 1080) if vertical else (960, 540)
    if clip:
        A, B = fr(clip[0]), fr(clip[1]); T = [(max(a, A), min(b, B), s, ip + max(0, A - a) / FPS, f) for a, b, s, ip, f in T if b > A and a < B]
    if missing and not draft: raise RuntimeError(f'{len(missing)} shots have no approved clip yet: ' + ', '.join(missing[:12]) + '. Make a draft instead.')
    workers = workers or (1 if watch.busy() else max(1, (os.cpu_count() or 2) // 3))
    with cf.ThreadPoolExecutor(workers) as ex: S = list(ex.map(lambda x: seg(c, work, x[0], *x[1], draft, size), enumerate(T)))
    lst = work / f'{out.stem}.txt'; lst.write_text(''.join("file '" + p.resolve().as_posix().replace("'", "'\\''") + "'\n" for p, _ in S), encoding='utf-8'); total = sum(t[1] - t[0] for t in T) / FPS; tmp = out.with_name('.' + out.name)
    ss = ['-ss', f'{clip[0]:.3f}'] if clip else []
    r = media.run([c['ffmpeg'], '-v', 'error', '-y', '-f', 'concat', '-safe', '0', '-i', str(lst), *ss, '-i', str(audio), '-map', '0:v', '-map', '1:a', '-c:v', 'copy', '-c:a', 'aac', '-b:a', '320k', '-af', f'apad,atrim=0:{total:.4f}' + (f',afade=t=in:d=0.05,afade=t=out:st={max(0, total - .6):.3f}:d=0.6' if clip else ''), '-t', f'{total:.4f}', '-movflags', '+faststart', str(tmp)])
    if r.returncode: raise RuntimeError(r.stderr.decode(errors='ignore')[-600:])
    os.replace(tmp, out); return dict(file=str(out), seconds=round(total, 2), shots=len(T), rendered=sum(x for _, x in S), reused=sum(not x for _, x in S), missing=missing, workers=workers)

def srt(lines, D):
    f = lambda t: '%02d:%02d:%02d,%03d' % (t // 3600, t % 3600 // 60, t % 60, round(t % 1 * 1000) % 1000); o = []
    for i, (a, t) in enumerate(lines): b = min(lines[i + 1][0] if i + 1 < len(lines) else D, a + 6); o.append(f'{i + 1}\n{f(a)} --> {f(b)}\n{t}\n')
    return '\n'.join(o)

def slices(c, sb, items, audio, vocals=None):
    """Vocal slices for the singing shots, cut to the exact shot. Uses the separated vocal when there is one."""
    n = 0; t = {q['key']: (q['start'], q['end']) for q in sb['shots'] if not q['reuse']}
    for i in items:
        if not i.get('audio') or i['shot'] not in t: continue
        o = pathlib.Path(c['media']) / i['audio']; o.parent.mkdir(parents=True, exist_ok=True); s, e = t[i['shot']]
        r = media.run([c['ffmpeg'], '-v', 'error', '-y', '-ss', str(s), '-t', str(min(15, e - s + .3)), '-i', str(vocals or audio), '-af', 'loudnorm=I=-16', '-b:a', '192k', str(o)])
        if r.returncode: raise RuntimeError(r.stderr.decode()[-300:])
        n += 1
    return n
