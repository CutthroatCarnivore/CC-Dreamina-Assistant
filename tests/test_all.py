"""Run: python tests/test_all.py   Needs Python 3.9+ and FFmpeg. Uses only generated songs and pictures.
Passing proves the code works. It does not prove that a real video looks good."""
import sys, os, json, pathlib, tempfile, subprocess, shutil, threading, time, urllib.request, urllib.parse, http.server, re
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); os.environ['CCDA_NO_OPEN'] = '1'
try: sys.stdout.reconfigure(encoding='utf-8')
except AttributeError: pass
from ccda import app, state, media, watch, assemble, prompts, scan, story, config, songs, videoforge, library as L
T = pathlib.Path(tempfile.mkdtemp(prefix='ccda test ')).resolve(); W = T / 'my workspace'; W.mkdir(); DL = T / 'Downloads'; DL.mkdir(); n = 0
(W / 'config.json').write_text(json.dumps(dict(downloads=[str(DL)])), encoding='utf-8'); FF = config.load(W)['ffmpeg']
def ff(*a): subprocess.run([FF, '-v', 'error', '-y', *map(str, a)], check=True)
def ok(c, m):
    global n; n += 1
    if not c: raise SystemExit(f'FAIL: {m}')
    print('ok  ', m, flush=True)
def fails(fn, text):
    try: fn()
    except Exception as e: return text.lower() in str(e).lower()
    return False
def age(p): os.utime(p, (time.time() - 30,) * 2); return p
def pic(p, seed): ff('-f', 'lavfi', '-i', f'cellauto=s=48x27:rule={seed}:random_seed={seed}', '-frames:v', 1, '-vf', 'scale=1920:1080:flags=bicubic', p); return age(p)
def vid(p, look, sec, extra=''): ff('-loop', 1, '-i', look, '-t', sec, '-vf', f"scale=1280:720,zoompan=z='1+0.0015*on':d=1:s=1280x720:fps=24{extra}", '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', p); return age(p)
LY = """[Verse 1]
I packed a paper lantern and a borrowed winter coat
The tide was writing letters on the side of every boat
[Pre-Chorus]
Hold the railing, count to three
Something loud is chasing me
[Chorus]
Run with me until the harbor lights go out
We can dance on every wave they warned about
[Breakdown]
[Bridge]
If I fall asleep before the morning
Tell the ocean I was here
[Chorus]
Run with me until the harbor lights go out
We can dance on every wave they warned about
[Outro]
Paper lantern, burning low"""
bpm, off, D = 150.0, .213, 64.0; b = 60 / bpm; WAV = T / 'my song.wav'
ff('-f', 'lavfi', '-i', f"aevalsrc='0.8*sin(2*PI*60*mod(t+{b-off:.5f},{b}))*exp(-25*mod(t+{b-off:.5f},{b}))+0.05*sin(2*PI*900*t)':s=44100:d={D}", WAV)

# empty workspace and first run
C = app.Core(W); C.started = 0; h = C.home(); ok(h['next'] is None and h['songs'] == [] and not h['profile']['ready'], 'a brand new workspace opens without errors')
C.save_profile(dict(artist='Test Artist', noun='the woman', pronoun='she', look='silver raincoat, short green hair', main_style='auto', realistic=True, always='The woman always wears a silver raincoat.', avoid='hats', clip_model='Seedance 2.5', look_model='Seedream 5.5', resolution='720P', require_free=True))
shutil.copy2(pic(T / 'me.png', 90), T / 'up.png'); C.add_ref('drawn', 'me.png', T / 'up.png'); ok(L.exists('refs/drawn 1.png') and L.CHARACTERS[L.LEAD]['refs']['drawn'], 'your own character picture is stored'); (T / 'bad.png').write_text('no'); ok(fails(lambda: C.add_ref('drawn', 'bad.png', T / 'bad.png'), 'will not open'), 'a broken picture is refused')
SONG = songs.add(C.c, 'Paper Lantern', LY, 'eurodance', 150); shutil.copy2(WAV, T / 'up.wav'); (T / 'x.wav').write_text('nope'); ok(fails(lambda: C.add_audio(SONG, 'x.wav', T / 'x.wav'), 'not a song'), 'a broken song file is refused'); C.add_audio(SONG, 'my song.wav', T / 'up.wav')
Q = [json.loads(l) for l in (W / 'planning/DREAMINA_QUEUE.jsonl').read_text(encoding='utf-8').splitlines()]; ok(len(Q) > 8, f'adding a song creates {len(Q)} prompts')
P = ' '.join(q['prompt'] for q in Q); ok('The woman: silver raincoat' in P and 'style picture' not in P and 'the woman' in P.lower() and not re.search(r'\b(the man|his|him|himself)\b', P, re.I), 'prompts describe the user, with the right pronouns'); ok(all('hats' in q['negative'] for q in Q), 'the never-show list is used')
ok(len({q['id'] for q in Q}) == len(Q) == len({q['output'] for q in Q}) and all(4 <= q['seconds'] <= 10 for q in Q if q['kind'] == 'clip'), 'no duplicate shots, every clip is 4 to 10 seconds')
ok(all(q['settings']['model'] == ('Seedance 2.5' if q['kind'] == 'clip' else 'Seedream 5.5') for q in Q) and not any('\\' in q['output'] for q in Q), 'every shot uses the chosen models')
# settings guard, free and paid
g = dict(model='Seedance 2.5', unlimited=True, cost=0, resolution='720P', seconds=8); chk = lambda **k: ' '.join(prompts.check_settings('clip', dict(g, **k)))
ok(chk() == '' and 'BLOCKED' in chk(model='Seedance 2.5 Fast') and 'BLOCKED' in chk(model='Seedance 2.0'), 'another model is blocked'); ok('CREDITS' in chk(cost=370) and 'CREDITS' in chk(unlimited=False) and 'CREDITS' in chk(cost=None), 'any cost is flagged')
d = C.public_profile(); d.update(require_free=False, clip_model='Some Other Model 9', resolution='1080P'); C.save_profile(d); ok(prompts.check_settings('clip', dict(model='some other model 9', cost=50, resolution='1080P', seconds=8)) == [] and 'Some Other Model 9' in (W / 'planning/MASTER_PRIORITY_QUEUE.md').read_text(encoding='utf-8'), 'users can choose another model and allow paid shots')
d.update(require_free=True, clip_model='Seedance 2.5', resolution='720P', realistic=False); C.save_profile(d); ok(not any(q['style'] == 'real' for q in map(json.loads, (W / 'planning/DREAMINA_QUEUE.jsonl').read_text(encoding='utf-8').splitlines())), 'realistic shots can be switched off'); d['realistic'] = True; C.save_profile(d)
shutil.copy2(T / 'me.png', T / 'up.png'); C.add_ref('real', 'photo.png', T / 'up.png'); ok(any(q['style'] == 'real' for q in map(json.loads, (W / 'planning/DREAMINA_QUEUE.jsonl').read_text(encoding='utf-8').splitlines())), 'realistic shots start once a photo is added')
# nothing can submit, nothing personal is in the source
SRC = {p: p.read_text(encoding='utf-8') for p in R.rglob('*') if p.suffix in ('.py', '.html', '.sh', '.command', '.bat', '.md', '.yml') and '.git' + os.sep not in str(p) and p != pathlib.Path(__file__).resolve()}
eng = ''.join(t for p, t in SRC.items() if p.parent.name == 'ccda'); ok(not re.search(r'capcut\.com|jimeng\.|selenium|playwright|pyautogui|osascript|https?://(?!127\.0\.0\.1|suno\.com|www\.w3\.org)[a-z]', eng), 'the program has no code that reaches Dreamina or clicks for you')
ok(not re.search(r'/Volumes/\w|/Users/[a-z]|[\w.]+@(?:gmail|icloud)|gh[pousr]_\w{20}|sk-\w{20}', ''.join(SRC.values())), 'no personal paths, songs or keys in the source'); ok(not [p for p in R.rglob('*') if p.suffix.lower() in ('.wav', '.mp3', '.lrc', '.mp4', '.db') and '.git' + os.sep not in str(p)], 'no media or databases in the source')
# clicking, downloads, matching, quality
first = C.st.next_up(1)[0]; it = C.item(first); ok(it['refs'][0]['there'] and it['kind'] == 'look', 'the first step shows a picture you can drag'); ok(not C.submitted(first['id'], dict(model='Seedream 5.5', unlimited=True, cost=8))['ok'] and C.st.one('select status from items where id=?', first['id'])['status'] == 'blocked', 'a priced shot becomes blocked'); C.st.set(first['id'], 'ready'); ok(C.submitted(first['id'], dict(model='Seedream 5.5', unlimited=True, cost=0, resolution='1920x1080'))['ok'], 'marking a click works')
p = pic(DL / 'dreamina-2026-12-25-1234.png', 30); r = C.w.scan(); ok(r and r[0]['item'] == first['id'] and r[0]['score'] == 100 and p.exists(), 'an unnamed download is filed and the original is kept')
pic(DL / 'dreamina-2026-12-25-1235.png', 45); r = C.w.scan(); ok(r and r[0]['item'] == first['id'], 'extra pictures from the same click are filed together')
shutil.copy2(p, DL / 'copy.png'); age(DL / 'copy.png'); ok(C.w.scan()[0]['result'] == 'already in the library', 'an exact duplicate is caught'); C.st.approve(C.st.one('select id from takes where item=?', first['id'])['id']); pic(DL / 'holiday photo.png', 110); ok(C.w.scan() == [], 'unrelated downloads are ignored')
clip = first['id'].replace('_look', '_clip'); sec = json.loads(C.st.one('select data from items where id=?', clip)['data'])['seconds']; vid(DL / 'dreamina-video.mp4', C.st.approved(first['id']), sec); r = C.w.scan(); ok(r[0]['item'] == clip and 'first frame' in r[0]['matched_by'] and r[0]['score'] >= 85, f"a clip is matched by its opening frame, score {r[0]['score']}")
bad = T / 'b.mp4'; vid(bad, C.st.approved(first['id']), sec, ",drawbox=c=black:t=fill:enable='between(t,1,2)'"); s, rep = media.score(C.c, bad, dict(kind='clip', seconds=sec), C.st.approved(first['id'])); ok(s < 85 and 'Black frames' in rep['problems'], 'black frames are caught')
vid(bad, p, 2); ok(any('Too short' in x for x in media.score(C.c, bad, dict(kind='clip', seconds=sec))[1]['problems']), 'a short clip is caught'); ff('-f', 'lavfi', '-i', 'color=gray:s=640x360:r=24', '-t', sec, bad); ok(any('freezes' in x for x in media.score(C.c, bad, dict(kind='clip', seconds=sec))[1]['problems']), 'a frozen clip is caught')
C.st.set(clip, 'redo'); ok(any(x['id'] == clip for x in C.st.next_up(60)), 'a rejected clip returns to the line'); ok(app.Core(W).st.one('select status from items where id=?', first['id'])['status'] == 'approved', 'progress survives a restart')
# beats and real timing
B = media.beats(C.c, WAV, 150); err = max(abs((x - off) / b - round((x - off) / b)) * b for x in B[4:-4]); ok(err < .03, f'beats found within {err*1000:.0f} ms'); lines = [l['text'] for s in story.sections(LY) for l in s['lines']]
(songs.folder(C.c, SONG) / f'lyrics [{SONG[:8]}].lrc').write_text('\n'.join(f'[00:{4+i*4.4:05.2f}]{t}' for i, t in enumerate(lines)), encoding='utf-8'); C.replan(); sb = C.storyboard(SONG); ok(sb['timing'].startswith('LRC') and sb['bpm_source'] == 'measured from audio', f"timed lyrics are used: {sb['timing']}"); ok(C.st.one('select status,live from items where id=?', first['id']) == dict(status='approved', live=1), 'approved work survives new timing')
ok(max(min(abs(q['start'] - x) for x in B) for q in sb['shots'][1:]) < .02 and all(abs(x['end'] - y['start']) < .01 for x, y in zip(sb['shots'], sb['shots'][1:])), 'every cut sits on a beat, with no gaps')
# editing
for q in sb['shots'][:5]:
    if q['reuse']: continue
    for st in q['styles']:
        i = C.st.one("select id,data from items where shot=? and style=? and kind='clip' and live=1", q['key'], st)
        if C.st.approved(i['id']): continue
        f = T / (i['id'] + '.mp4'); vid(f, pic(T / f"{i['id']}.png", sum(map(ord, i['id'])) % 200 + 20), json.loads(i['data'])['seconds']); t = C.w.take(f, item=i['id']); C.st.approve(C.st.one('select id from takes where path=?', t['path'])['id'])
o = C.build(SONG, 'draft')[0]; i = media.probe(C.c, o['file']); ok(abs(i['dur'] - D) < .15 and i['audio'] and i['fps'] == 24 and o['missing'], f"a draft builds with gaps listed, {i['dur']:.2f}s"); ok(C.build(SONG, 'draft')[0]['rendered'] == 0, 'a second build renders nothing again'); ok((pathlib.Path(o['file']).parent / 'Paper Lantern.srt').exists(), 'captions are written'); ok(fails(lambda: C.build(SONG, 'final'), 'no approved clip'), 'the finished video refuses gaps')
have = sb['shots'][:2]; pick = lambda sh, st: next((r['path'] for r in C.st.rows("select t.path from takes t join items i on i.id=t.item where i.shot=? and i.style=? and i.kind='clip' and t.state='approved'", sh, st)), None)
f = assemble.build(C.c, dict(sb, shots=have), pick, WAV, B, T / 'final.mp4'); i = media.probe(C.c, f['file']); ok((i['w'], i['h']) == (1920, 1080) and abs(i['dur'] - have[-1]['end']) < .15, 'full quality is 1920x1080'); f = assemble.build(C.c, dict(sb, shots=have), pick, WAV, B, T / 'v.mp4', clip=(1, 7), vertical=True); i = media.probe(C.c, f['file']); ok((i['w'], i['h']) == (1080, 1920), 'vertical cut is 1080x1920')
ok(assemble.slices(C.c, sb, [json.loads(r['data']) for r in C.st.rows("select data from items where kind='clip' and live=1")], WAV) > 0, 'vocal slices are cut for lip sync')
# neighbors
j = C.videoforge(SONG)['file']; cfg, au = videoforge.read(j); ok(cfg['title'] == 'Paper Lantern' and cfg['lyrics'].startswith('[00:') and au == WAV.read_bytes(), 'VideoForge job is valid')
fake = T / 'CC-Suno-Downloader'; fake.mkdir(); SID = '11111111-2222-4333-8444-555555555555'; (fake / 'agent_cli.py').write_text(f'''import sys, json
if sys.argv[1] == "inspect": print(json.dumps(dict(url="u", title="Demo List", kind="playlist", tracks=[dict(id="{SID}", title="Linked Song", art="", duration={D}, target_bpm=150, style_prompt="trance")])) if "ok" in sys.argv[2] else json.dumps(dict(status="blocked", reason="Paste a Suno share, song, album or playlist URL")))
else: print(json.dumps(dict(id=sys.argv[2], assets=dict(wav={str(WAV)!r}, mp3=None, lrc=None, track_art=None), missing=["lrc"])))''', encoding='utf-8')
d = C.public_profile(); d['suno_downloader'] = str(fake); C.save_profile(d); r = songs.from_suno(C.c, 'https://suno.com/playlist/ok'); C.replan(); ok(r['songs'] == [dict(id=SID, title='Linked Song', audio=True, lyrics=False)] and any(x['id'] == SID for x in C.songs()) and C.ix[SID[:8]]['audio'] == str(WAV), 'Suno links work through CC-Suno-Downloader, files used in place'); ok(fails(lambda: songs.from_suno(C.c, 'nope'), 'Paste a Suno'), 'its error messages are passed on')
# another computer
e = dict(os.environ, PYTHONPATH=str(R)); r = subprocess.run([sys.executable, '-m', 'ccda', '--workspace', str(W), 'bundle', SONG], env=e, capture_output=True, text=True, encoding='utf-8'); ok((W / 'bundles' / SONG[:8]).is_dir(), 'bundle is written' + r.stderr[-300:]); M = shutil.move(str(W / 'bundles' / SONG[:8]), str(T / 'other computer')); r = subprocess.run([sys.executable, '-m', 'ccda', '--workspace', '.', 'build', SONG[:8]], cwd=M, capture_output=True, text=True, encoding='utf-8'); ok(r.returncode == 0 and len(json.loads(r.stdout)[0]['missing']) == len(o['missing']), 'the bundle renders somewhere else' + r.stderr[-400:])
# local page
app.H.core = C; v = http.server.ThreadingHTTPServer(('127.0.0.1', 0), app.H); threading.Thread(target=v.serve_forever, daemon=True).start(); U = f'http://127.0.0.1:{v.server_port}'
def code(path, h={}, data=None):
    try: return urllib.request.urlopen(urllib.request.Request(U + path, headers=h, data=data)).status
    except urllib.error.HTTPError as x: return x.code
q = urllib.parse.quote; ok(code('/') == 200 and code('/api/home') == 200 and code('/file?p=' + q(str(W / 'refs/drawn 1.png'))) == 200, 'the page answers'); ok(code('/file?p=' + q(str(W / 'profile.json'))) == 404 and code('/file?p=' + q(str(WAV))) == 404, 'the page will not serve other files')
ok(code('/api/status', {'Origin': 'https://evil.example'}, b'{}') == 403 and code('/', {'Host': 'evil.example'}) == 403 and code('/upload/ref?name=a.png', {}, b'x') == 403, 'other websites cannot use it'); ok(code('/upload/ref?kind=drawn&name=b.png', {'X-CC': '1'}, (T / 'me.png').read_bytes()) == 200, 'uploads work')
v.shutdown(); print(f'\n{n} checks passed on {sys.platform}, Python {sys.version.split()[0]}'); shutil.rmtree(T, ignore_errors=True)
