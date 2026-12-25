"""Matches your real WAV and LRC files to the plans, measures beats, and rebuilds every plan with true timing."""
import pathlib, json, re, datetime
from . import media, plans, prompts, songs, config, library as L
AUD = ('.wav', '.flac', '.mp3', '.m4a')

def index(roots):
    """Suno ID (full or first 8) -> {audio, lrc}. Knows the CC Backup, Catalog and Downloader folder layouts."""
    out = {}
    for r in roots:
        r = pathlib.Path(r)
        if not r.is_dir(): continue
        for p in r.rglob('*'):
            x = p.suffix.lower()
            if x not in AUD + ('.lrc',) or p.name.startswith('.'): continue
            m = re.search(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', str(p)); b = re.search(r'\[([0-9a-f]{8})\]', p.name)
            k = b[1] if b else m[0][:8] if m else None
            if not k: continue
            e = out.setdefault(k, {}); t = 'lrc' if x == '.lrc' else 'audio'
            if t not in e or (t == 'audio' and AUD.index(x) < AUD.index(pathlib.Path(e[t]).suffix.lower())): e[t] = str(p)
    return out

def find(c):
    ix = index(config.audio_roots(c))
    for p in (pathlib.Path(c['root']) / 'songs').glob('*/song.json'):              # audio that CC-Suno-Downloader already holds is used in place
        s = json.loads(p.read_text(encoding='utf-8'))
        if s.get('audio') and pathlib.Path(s['audio']).exists(): ix.setdefault(s['id'][:8], {}).setdefault('audio', s['audio'])
    return ix

def refresh(c, only=None, measure=True):
    root = pathlib.Path(c['root']); L.use(config.profile(c), root); raw = songs.load_all(c); t = root / 'data/treatments.json'; tr = json.loads(t.read_text(encoding='utf-8')) if t.exists() else {}; ix = find(c); cache = root / 'data/beats.json'; B = json.loads(cache.read_text(encoding='utf-8')) if cache.exists() else {}
    def lrc(s): p = ix.get(s['primary'][:8], {}).get('lrc'); return pathlib.Path(p).read_text(encoding='utf-8', errors='ignore') if p else None
    def bt(s):
        k = s['primary'][:8]
        if k not in B and measure and ix.get(k, {}).get('audio') and (only is None or k in only): B[k] = media.beats(c, ix[k]['audio'], s.get('bpm')); cache.write_text(json.dumps(B))
        return B.get(k)
    old = {}; db = root / 'production.db'; mf = pathlib.Path(c['planning']) / 'MASTER_PRIORITY_QUEUE.json'
    if db.exists() and mf.exists():                                                    # remember every shot that has work in progress
        from .state import State
        work = {}
        for r in State(db).rows("select distinct song, shot from items where live=1 and (status in ('submitted','review','approved') or id in (select item from takes where item is not null))"): work.setdefault(r['song'], set()).add(r['shot'])
        for q in json.loads(mf.read_text(encoding='utf-8')):
            f = pathlib.Path(c['planning']) / q['folder'] / 'storyboard.json'
            if q['primary'] in work and f.exists(): old[q['primary']] = [x for x in json.loads(f.read_text(encoding='utf-8'))['shots'] if not x['reuse'] and x['key'] in work[q['primary']]]
    S, st = plans.write(c['planning'], raw, tr, lrc_for=lrc, beats_for=bt, keep_for=lambda s: old.get(s['primary'])); known = {x['id'][:8] for x in raw}
    rep = dict(st, audio_found=sum('audio' in ix.get(s['primary'][:8], {}) for s in S), lrc_found=sum('lrc' in ix.get(s['primary'][:8], {}) for s in S), needs_audio=[x['t'] for x in raw if not x.get('d')], missing_audio=[s['title'] for s in S if 'audio' not in ix.get(s['primary'][:8], {})], missing_lrc=[s['title'] for s in S if 'lrc' not in ix.get(s['primary'][:8], {})], backup_ids_not_in_public_catalog=sorted(set(ix) - known))
    (pathlib.Path(c['planning']) / 'SCAN REPORT.json').write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding='utf-8'); return ix, rep

def assets(c, items):
    """Which reference files exist, once each."""
    from . import config
    need = {}
    for i in items:
        for r in i['refs']:
            if not r['path'].startswith('audio/') and '/' in r['path']: need.setdefault(r['path'], [r['role'], 0])[1] += 1
    return [dict(path=p, role=r, used=n, there=pathlib.Path(config.real(c, p)).exists()) for p, (r, n) in sorted(need.items(), key=lambda x: -x[1][1])]
