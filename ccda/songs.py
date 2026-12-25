"""Your songs. Add them by hand, or by Suno link through CC-Suno-Downloader."""
import json, pathlib, re, uuid, datetime, subprocess, sys, os
from . import media, library as L

def load_all(c):
    """The optional bulk catalog (data/raw.json) plus every song in songs/."""
    root = pathlib.Path(c['root']); f = root / 'data/raw.json'; out = json.loads(f.read_text(encoding='utf-8')) if f.exists() else []; have = {x['id'] for x in out}
    for p in sorted((root / 'songs').glob('*/song.json')):
        s = json.loads(p.read_text(encoding='utf-8'))
        if s['id'] not in have and s.get('d'): out.append(s); have.add(s['id'])
    return out

def folder(c, sid, title=None):
    d = pathlib.Path(c['root']) / 'songs'; f = next((p.parent for p in d.glob('*/song.json') if json.loads(p.read_text(encoding='utf-8'))['id'] == sid), None)
    return f or d / ((re.sub(r'[^\w -]', '', title or 'Song').strip()[:60] or 'Song') + f' [{sid[:8]}]')

def add(c, title, lyrics='', style='', bpm=None, lrc='', sid=None, duration=None, model='added', tags=None):
    if not title.strip(): raise ValueError('Give the song a name.')
    sid = str(uuid.UUID(sid)) if sid else str(uuid.uuid4()); d = folder(c, sid, title); d.mkdir(parents=True, exist_ok=True)
    if bpm: style = f'{style}, {float(bpm):g} BPM'.strip(', ')
    if not lyrics.strip() and lrc:
        from .story import parse_lrc
        lyrics = '\n'.join(t for _, t in parse_lrc(lrc))
    s = dict(id=sid, t=title.strip(), v=model, d=duration, g=style if tags is None else tags, s=style, p=lyrics, pl=0, up=0, cm=0, cr=datetime.datetime.now().isoformat(), al=[], im=None)
    (d / 'song.json').write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding='utf-8')
    if lrc: (d / f'lyrics [{sid[:8]}].lrc').write_text(lrc, encoding='utf-8')
    return sid

def attach_audio(c, sid, path):
    """Checks that the audio really opens, then stores its length."""
    i = media.probe(c, path)
    if not i or not i['audio'] or i['dur'] < 5: raise ValueError('That file is not a song I can open. Use WAV, MP3, FLAC or M4A.')
    f = folder(c, sid) / 'song.json'; s = json.loads(f.read_text(encoding='utf-8')); s['d'] = round(i['dur'], 3); f.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding='utf-8'); return s

# ---- CC-Suno-Downloader, through its documented JSON command line. Nothing is copied from it and no download is started.
def suno(c, *args):
    d = pathlib.Path(L.P['suno_downloader'] or pathlib.Path(__file__).resolve().parent.parent.parent / 'CC-Suno-Downloader').expanduser()
    if not (d / 'agent_cli.py').exists(): raise ValueError('CC-Suno-Downloader was not found. Set its folder in Settings.')
    e = dict(os.environ); 
    if L.P['suno_data']: e['CC_SUNO_DATA'] = L.P['suno_data']
    r = subprocess.run([sys.executable, 'agent_cli.py', *args], cwd=d, env=e, capture_output=True, text=True, encoding='utf-8', timeout=90)
    try: j = json.loads(r.stdout)
    except ValueError: raise ValueError('CC-Suno-Downloader did not answer: ' + (r.stderr.strip().splitlines() or ['no output'])[-1])
    if j.get('status') == 'blocked': raise ValueError(j['reason'])
    return j

def from_suno(c, url):
    """Adds every song behind a Suno song, share, album or playlist link. Uses files you already exported."""
    j = suno(c, 'inspect', url); out = []
    for t in j['tracks']:
        files = {}
        if t.get('duration'):
            try: files = suno(c, 'plan', t['id'], '--duration', str(t['duration']), '--title', t['title'])['assets']
            except ValueError: files = {}
        lrc = pathlib.Path(files['lrc']).read_text(encoding='utf-8-sig') if files.get('lrc') else ''; f = folder(c, t['id'], t['title']) / 'song.json'
        if not f.exists(): add(c, t['title'], style=t.get('style_prompt', ''), bpm=t.get('target_bpm') if 'bpm' not in t.get('style_prompt', '').lower() else None, lrc=lrc, sid=t['id'], duration=t.get('duration'), model='suno')
        au = files.get('wav') or files.get('mp3'); s = json.loads(f.read_text(encoding='utf-8')); s['audio'] = au; s['al'] = [j['title']] if j['kind'] in ('album', 'playlist') else s['al']; f.write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding='utf-8')
        out.append(dict(id=t['id'], title=t['title'], audio=bool(au), lyrics=bool(lrc)))
    return dict(title=j['title'], songs=out)
