"""Where things live. Your workspace is a normal folder that holds everything personal. It is never inside the program."""
import json, os, pathlib, shutil, sys
from . import library as L
APP = pathlib.Path(__file__).resolve().parent.parent
D = {'downloads': [str(pathlib.Path.home() / 'Downloads')], 'audio_roots': [], 'path_map': {}, 'port': 8771, 'ffmpeg': '', 'ffprobe': '', 'encoder': ''}

def workspace(home=None):
    return pathlib.Path(home or os.environ.get('CCDA_HOME') or pathlib.Path.home() / 'CC Dreamina Assistant').resolve()

def load(home=None):
    h = workspace(home); h.mkdir(parents=True, exist_ok=True); c = dict(D, root=str(h), planning=str(h / 'planning'), media=str(h / 'media')); f = h / 'config.json'
    if f.exists(): c.update(json.loads(f.read_text(encoding='utf-8')))
    for t in ('ffmpeg', 'ffprobe'):
        if not c[t]: c[t] = next((b for b in (f'/opt/homebrew/bin/{t}', f'/usr/local/bin/{t}') if os.path.exists(b)), None) or shutil.which(t) or t
    for d in ('refs', 'songs', 'data'): (h / d).mkdir(exist_ok=True)
    L.use(profile(c), h); return c

def profile(c):
    f = pathlib.Path(c['root']) / 'profile.json'; return json.loads(f.read_text(encoding='utf-8')) if f.exists() else {}

def save_profile(c, p):
    f = pathlib.Path(c['root']) / 'profile.json'; t = f.with_suffix('.tmp'); t.write_text(json.dumps(p, indent=1, ensure_ascii=False), encoding='utf-8'); os.replace(t, f); L.use(p, c['root'])

def real(c, path):
    """Turns a path from a plan into a real one. path_map lets one workspace move between computers."""
    for a, b in c['path_map'].items():
        if path.startswith(a): return b + path[len(a):]
    p = pathlib.Path(path)
    if p.is_absolute() or path.startswith('/'): return path
    w = pathlib.Path(c['root']) / p; return str(w if w.exists() or path.startswith('refs/') else pathlib.Path(c['media']) / p)

def audio_roots(c): return [str(pathlib.Path(c['root']) / 'songs')] + list(c['audio_roots'])
