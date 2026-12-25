"""Local dashboard on 127.0.0.1. It shows you what to paste and tracks what you did. It never talks to Dreamina."""
import webbrowser, re, os, shutil, tempfile, json, http.server, urllib.parse, pathlib, threading, time, mimetypes, subprocess, sys, traceback
from . import config, state, watch, assemble, scan, prompts, story, media, songs, videoforge, library as L, __version__
WEB = pathlib.Path(__file__).parent / 'dashboard.html'

class Core:
    def __init__(s, home=None):
        s.c = config.load(home); s.st = state.State(pathlib.Path(s.c['root']) / 'production.db'); s.w = watch.Watcher(s.c, s.st); s.lock = threading.Lock(); s.jobs = {}; s.recent = []
        q = pathlib.Path(s.c['planning']) / 'DREAMINA_QUEUE.jsonl'
        if q.exists(): s.sync = s.st.sync(s.c['planning'])
        s.ix = {}
        if songs.load_all(s.c) and not q.exists(): s.replan()
    def queue_file(s):
        f = pathlib.Path(s.c['planning']) / 'MASTER_PRIORITY_QUEUE.json'; return json.loads(f.read_text(encoding='utf-8')) if f.exists() else []
    def replan(s):
        """Rebuild every plan from the current songs and settings. Approved work stays."""
        s.ix, rep = scan.refresh(s.c); s.sync = s.st.sync(s.c['planning']); return {k: v for k, v in rep.items() if not isinstance(v, list)}
    def songs(s):
        done = {r['song']: r for r in s.st.rows("select song,count(*) n,sum(status='approved') ok,sum(status='submitted') sub,sum(status='review') rev,sum(status='blocked') blk,sum(status='redo') redo,sum(tier='A') a,sum(tier='A' and status='approved') aok from items where live=1 group by song")}
        return [dict(rank=x['rank'], id=x['primary'], title=x['title'], score=x['score'], folder=x['folder'], why=x['pin_why'], season=x['season'], timing=x['timing'], directed=x['directed'], style=x['video_style'], **{k: (done.get(x['primary']) or {}).get(k, 0) for k in ('n','ok','sub','rev','blk','redo','a','aok')}) for x in s.queue_file() if x['rank']]
    def item(s, r):
        if not r: return None
        d = json.loads(r['data']); refs = []
        for x in d['refs']:
            p = x['path']; look = next((n for n in d['needs'] if p == n + '.png'), None)
            f = (s.st.approved(look) if look else None) or config.real(s.c, p); refs.append(dict(role=x['role'], file=str(f), name=pathlib.Path(p).name, there=pathlib.Path(f).exists()))
        T = s.st.rows('select id,path,score,report,state from takes where item=? order by score desc', r['id'])
        for t in T: t['report'] = json.loads(t['report'])
        return dict({k: r[k] for k in ('id','song','title','rank','shot','tier','kind','style','status','note','output')}, prompt=d['prompt'], negative=d['negative'], settings=d['settings'], seconds=d.get('seconds'), loaded_in=d.get('loaded_in'), number=d['number'], at=d['at'], refs=refs, takes=T, waiting=[n for n in d['needs'] if not s.st.approved(n)])
    def home(s, song=None):
        n = s.st.next_up(6, song); rv = s.st.rows("select * from items where status='review' and live=1 and (? is null or song=?) order by rank, ord limit 12", song, song)
        return dict(next=s.item(n[0]) if n else None, after=[dict(id=x['id'], title=x['title'], kind=x['kind'], shot=x['shot'], style=x['style']) for x in n[1:]], review=[s.item(x) for x in rv], waiting=s.st.rows("select id,title,updated from items where status='submitted' and live=1 order by updated"), unsorted=s.st.rows('select id,path from takes where item is null'), songs=s.songs(), recent=s.recent[-6:], profile=s.public_profile(), version=__version__, tools=s.tools(), unfinished=[dict(id=x['id'], title=x['t']) for x in songs.load_all(s.c) if not x.get('d')] if s.queue_file() == [] else [], live=watch.busy(), jobs=s.jobs)
    def tools(s): return dict(ffmpeg=bool(shutil.which(s.c['ffmpeg'])), ffprobe=bool(shutil.which(s.c['ffprobe'])))
    def public_profile(s):
        p = config.profile(s.c); ch = L.CHARACTERS[L.LEAD]; m = L.MODELS
        return dict(ready=bool(p), artist=L.P['artist'], noun=ch['noun'], pronoun=ch['pronoun'], look=config.profile(s.c).get('characters', {}).get(L.LEAD, {}).get('look', '') or (ch['drawn'] if ch['drawn'] != ch['noun'] else ''), always=ch['always'], avoid=ch['avoid'], drawn=len(ch['refs'].get('drawn') or []), real=len(ch['refs'].get('real') or []), main_style=L.P['main_style'], realistic=L.P['realistic'], styles={k: v[0] for k, v in L.STYLES.items() if k != 'real'},
            clip_model=m['clip']['model'], look_model=m['look']['model'], resolution=m['clip']['resolution'], require_free=m['clip']['require_free'], suno_downloader=L.P['suno_downloader'], suno_data=L.P['suno_data'], workspace=str(s.c['root']))
    def save_profile(s, d):
        p = config.profile(s.c); k = p.setdefault('lead', 'lead'); ch = p.setdefault('characters', {}).setdefault(k, {}); t = lambda n: str(d.get(n) or '').strip()
        p.update(artist=t('artist'), main_style=d.get('main_style') if d.get('main_style') in L.STYLES else 'auto', realistic=bool(d.get('realistic')), suno_downloader=t('suno_downloader'), suno_data=t('suno_data'))
        ch.update(name=t('artist') or 'Lead artist', noun=t('noun') or 'the singer', pronoun=d['pronoun'] if d.get('pronoun') in ('he', 'she', 'they') else 'they', always=t('always'), avoid=t('avoid')); ch.setdefault('refs', dict(drawn=[], real=[]))
        if t('look') != s.public_profile()['look'] or 'drawn' not in ch or 'look' in ch: ch.update(look=t('look'), drawn=ch['noun'] + (': ' + t('look') if t('look') else ', same character as in the picture'), real=f"{ch['noun']}, exactly the same face and build as in the photo, {t('look') or 'same clothes'}")
        m = p.setdefault('models', {}); free = bool(d.get('require_free')); m['clip'] = {**m.get('clip', {}), 'model': t('clip_model') or 'Seedance 2.5', 'resolution': t('resolution') or '720P', 'require_free': free}; m['look'] = {**m.get('look', {}), 'model': t('look_model') or 'Seedream 5.5', 'require_free': free}
        config.save_profile(s.c, p); return s.replan() if songs.load_all(s.c) else {}
    def add_ref(s, kind, name, f):
        ext = pathlib.Path(name).suffix.lower()
        if ext not in ('.png', '.jpg', '.jpeg', '.webp') or not media.dhash(s.c, f): raise ValueError('That picture will not open. Use PNG, JPG or WEBP.')
        p = config.profile(s.c); k = p.get('lead', 'lead'); refs = p.setdefault('characters', {}).setdefault(k, {}).setdefault('refs', dict(drawn=[], real=[])); L_ = refs.setdefault(kind, [])
        if len(L_) >= 3: L_.pop(0)
        n = 1
        while (pathlib.Path(s.c['root']) / f'refs/{kind} {n}{ext}').exists(): n += 1
        shutil.move(str(f), pathlib.Path(s.c['root']) / f'refs/{kind} {n}{ext}'); L_.append([f'refs/{kind} {n}{ext}', 'face and outfit']); config.save_profile(s.c, p)
        if songs.load_all(s.c): s.replan()
    def add_audio(s, sid, name, f):
        ext = pathlib.Path(name).suffix.lower()
        if ext not in scan.AUD: raise ValueError('Use a WAV, MP3, FLAC or M4A file.')
        songs.attach_audio(s.c, sid, f); d = songs.folder(s.c, sid); shutil.move(str(f), d / f'song [{sid[:8]}]{ext}'); return s.replan()
    def videoforge(s, song):
        sb = s.storyboard(song); s.ix = s.ix or scan.find(s.c); f = s.ix.get(song[:8], {})
        if not f.get('audio'): raise RuntimeError('This song needs its audio file first.')
        q = next(x for x in s.queue_file() if x['primary'].startswith(song)); n = re.sub(r'[^\w -]', '', q['title']).strip() or 'Song'; d = pathlib.Path(L.P['videoforge_jobs'] or pathlib.Path(s.c['root']) / 'videoforge')
        return dict(file=videoforge.write(d / f'{n}.vfjob', q['title'], f['audio'], pathlib.Path(f['lrc']).read_text(encoding='utf-8-sig', errors='ignore') if f.get('lrc') else '', sb['style'], sb['cast']))
    def submitted(s, item, seen):
        r = s.st.one('select * from items where id=?', item); bad = prompts.check_settings(r['kind'], dict(seen, seconds=json.loads(r['data']).get('seconds', 5)))
        if bad: s.st.set(item, 'blocked', bad[0]); return dict(ok=False, problems=bad)
        s.st.set(item, 'submitted'); return dict(ok=True)
    def storyboard(s, song):
        f = next(x['folder'] for x in s.queue_file() if x['primary'].startswith(song)); return json.loads((pathlib.Path(s.c['planning']) / f / 'storyboard.json').read_text(encoding='utf-8'))
    def build(s, song, mode='draft'):
        sb = s.storyboard(song); s.ix = s.ix or scan.find(s.c); f = s.ix.get(song[:8], {}); au = f.get('audio')
        if not au: raise RuntimeError('No audio file found for this song. Add it, or press Refresh songs.')
        B = media.beats(s.c, au, sb['bpm']); pick = lambda sh, st: next((r['path'] for r in s.st.rows("select t.path from takes t join items i on i.id=t.item where i.song like ? and i.shot=? and i.style=? and i.kind='clip' and t.state='approved'", song[:8] + '%', sh, st)), None)
        t = s.st.one('select title from items where song like ?', song[:8] + '%')['title']; d = pathlib.Path(s.c['root']) / 'renders' / ''.join(ch for ch in t if ch.isalnum() or ch in ' -_').strip(); d.mkdir(parents=True, exist_ok=True); n = d.name; out = []
        out.append(assemble.build(s.c, sb, pick, au, B, d / f'{n} {"DRAFT" if mode == "draft" else "FULL"}.mp4', draft=mode == 'draft'))
        if mode == 'final':
            for h in story.highlights(sb, sb['shots'][-1]['end']): out.append(assemble.build(s.c, sb, pick, au, B, d / f"{n} {h['name']} 9x16.mp4", clip=(h['start'], h['end']), vertical=True))
        if f.get('lrc'): (d / f'{n}.srt').write_text(assemble.srt(story.parse_lrc(pathlib.Path(f['lrc']).read_text(encoding='utf-8-sig', errors='ignore')), sb['shots'][-1]['end']), encoding='utf-8')
        return out
    def job(s, name, fn):
        if s.jobs.get(name, {}).get('state') == 'running': return
        s.jobs[name] = dict(state='running')
        def go():
            try: s.jobs[name] = dict(state='done', result=fn())
            except Exception as e: s.jobs[name] = dict(state='failed', error=str(e)); traceback.print_exc()
        threading.Thread(target=go, daemon=True).start()
    def loop(s):
        while True:
            try:
                with s.lock: s.recent += s.w.scan(only_new=s.started)
            except Exception: traceback.print_exc()
            time.sleep(15 if watch.busy() else 4)

class H(http.server.BaseHTTPRequestHandler):
    core = None; protocol_version = 'HTTP/1.1'
    def log_message(s, *a): pass
    def out(s, code, body, ct='application/json'):
        b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode(); s.send_response(code); s.send_header('Content-Type', ct); s.send_header('Content-Length', str(len(b))); s.send_header('Cache-Control', 'no-store'); s.end_headers(); s.wfile.write(b)
    def ok_host(s): return (s.headers.get('Host') or '').split(':')[0] in ('127.0.0.1', 'localhost')
    def do_GET(s):
        if not s.ok_host(): return s.out(403, {'error': 'local only'})
        u = urllib.parse.urlparse(s.path); q = dict(urllib.parse.parse_qsl(u.query)); C = s.core
        try:
            if u.path == '/': return s.out(200, WEB.read_bytes(), 'text/html; charset=utf-8')
            if u.path == '/api/home': return s.out(200, C.home(q.get('song') or None))
            if u.path == '/api/items': return s.out(200, [C.item(r) for r in C.st.rows('select * from items where song=? and live=1 order by ord', q['song'])])
            if u.path == '/api/plan':
                f = next(x['folder'] for x in C.songs() if x['id'] == q['song']); return s.out(200, (pathlib.Path(C.c['planning']) / f / 'PRODUCTION PLAN.md').read_bytes(), 'text/plain; charset=utf-8')
            if u.path == '/file': return s.file(q['p'])
            s.out(404, {'error': 'not found'})
        except Exception as e: s.out(500, {'error': str(e)})
    def file(s, p):
        f = pathlib.Path(p).resolve(); C = s.core
        allowed = f.is_file() and (f.is_relative_to(pathlib.Path(C.c['media']).resolve()) or f.is_relative_to((pathlib.Path(C.c['root']) / 'refs').resolve()) or C.st.one('select 1 from takes where path=?', p) or C.st.one('select 1 from items where instr(data, ?)>0 limit 1', json.dumps(p, ensure_ascii=False)) or any(str(f).startswith(str(pathlib.Path(b).resolve())) for b in C.c['path_map'].values()))
        if not allowed or f.suffix.lower() not in watch.EXT: return s.out(404, {'error': 'missing'})
        n = f.stat().st_size; a, b = 0, n - 1; r = s.headers.get('Range')
        if r: x = r.split('=')[1].split('-'); a = int(x[0] or 0); b = min(int(x[1]) if x[1] else n - 1, n - 1)
        s.send_response(206 if r else 200); s.send_header('Content-Type', mimetypes.guess_type(f.name)[0] or 'application/octet-stream'); s.send_header('Accept-Ranges', 'bytes'); s.send_header('Content-Length', str(b - a + 1))
        if r: s.send_header('Content-Range', f'bytes {a}-{b}/{n}')
        s.end_headers()
        with f.open('rb') as h:
            h.seek(a); left = b - a + 1
            while left > 0:
                d = h.read(min(1 << 18, left))
                if not d: break
                s.wfile.write(d); left -= len(d)
    def do_POST(s):
        o = s.headers.get('Origin')
        if not s.ok_host() or (o and urllib.parse.urlparse(o).hostname not in ('127.0.0.1', 'localhost')): return s.out(403, {'error': 'local only'})
        C = s.core; u = urllib.parse.urlparse(s.path); p = u.path; size = int(s.headers.get('Content-Length') or 0)
        try:
            if p in ('/upload/ref', '/upload/audio'):
                if s.headers.get('X-CC') != '1': return s.out(403, {'error': 'local only'})
                q = dict(urllib.parse.parse_qsl(u.query)); limit = 2_000_000_000 if p.endswith('audio') else 50_000_000
                if not 0 < size <= limit: s.close_connection = True; return s.out(400, {'error': 'That file is too big or empty.'})
                fd, tmp = tempfile.mkstemp(suffix=pathlib.Path(q['name']).suffix, dir=C.c['root'])
                try:
                    with os.fdopen(fd, 'wb') as h:
                        left = size
                        while left > 0:
                            b = s.rfile.read(min(1 << 20, left))
                            if not b: break
                            h.write(b); left -= len(b)
                    with C.lock:
                        if p.endswith('ref'): C.add_ref('real' if q.get('kind') == 'real' else 'drawn', q['name'], tmp)
                        else: C.add_audio(q['id'], q['name'], tmp)
                finally:
                    if os.path.exists(tmp): os.unlink(tmp)
                return s.out(200, {'ok': True})
            d = json.loads(s.rfile.read(size) or b'{}')
            with C.lock:
                if p == '/api/profile': C.save_profile(d); return s.out(200, {'ok': True})
                if p == '/api/song': return s.out(200, {'id': songs.add(C.c, d.get('title', ''), d.get('lyrics', ''), d.get('style', ''), d.get('bpm') or None, d.get('lrc', ''))})
                if p == '/api/suno': r = songs.from_suno(C.c, d['url']); C.replan(); return s.out(200, r)
                if p == '/api/videoforge': return s.out(200, C.videoforge(d['song']))
                if p == '/api/submitted': return s.out(200, C.submitted(d['id'], d['seen']))
                if p == '/api/status': C.st.set(d['id'], d['status'], d.get('note')); return s.out(200, {'ok': True})
                if p == '/api/approve': return s.out(200, C.st.approve(int(d['take'])) and {'ok': True})
                if p == '/api/assign': t = C.st.one('select path from takes where id=? and item is null', int(d['take'])); return s.out(200, C.w.take(t['path'], item=d['id']))
                if p == '/api/reveal':
                    f = pathlib.Path(d['file'])
                    if f.exists() and not os.environ.get('CCDA_NO_OPEN'):
                        if sys.platform == 'darwin': subprocess.run(['open', '-R', str(f)])
                        elif sys.platform == 'win32': subprocess.run(f'explorer /select,"{f}"')
                        elif shutil.which('xdg-open'): subprocess.Popen(['xdg-open', str(f.parent)])
                    return s.out(200, {'ok': f.exists()})
            if p == '/api/scan': C.job('scan', C.replan); return s.out(200, {'ok': True})
            if p == '/api/build': C.job('video', lambda: C.build(d['song'], d.get('mode', 'draft'))); return s.out(200, {'ok': True})
            s.out(404, {'error': 'not found'})
        except Exception as e: s.out(500, {'error': str(e)})

def serve(home=None, port=None, open_browser=False):
    C = Core(home); C.started = time.time() - 6 * 3600; H.core = C; P = port or C.c['port']; url = f'http://127.0.0.1:{P}'
    try: v = http.server.ThreadingHTTPServer(('127.0.0.1', P), H)
    except OSError:
        print(f'Already running at {url}')
        if open_browser: webbrowser.open(url)
        return
    threading.Thread(target=C.loop, daemon=True).start(); print(f'CC Dreamina Assistant {__version__}\nOpen {url}\nYour files: {C.c["root"]}\nClose this window to stop.', flush=True)
    if open_browser: threading.Timer(1, webbrowser.open, [url]).start()
    try: v.serve_forever()
    except KeyboardInterrupt: pass
