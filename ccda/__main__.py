"""python3 -m ccda [--workspace FOLDER] <start | serve | scan | next | status | add FILE [ITEM] | build SONG [draft|final] | slices SONG [vocals.wav] | bundle SONG | videoforge SONG | suno LINK | assets | version>"""
import os, sys, json, pathlib, shutil
from . import app, scan, assemble, media, songs, config, __version__
def main(a):
    if not a or a[0] in ('-h', '--help', 'help'): print(__doc__); return
    if a[0] == '--workspace': os.environ['CCDA_HOME'] = a[1]; a = a[2:] or ['start']
    if a[0] == 'version': return print(__version__)
    if a[0] in ('serve', 'start'): return app.serve(open_browser=a[0] == 'start')
    if a[0] == 'scan': C = app.Core(); C.ix, r = scan.refresh(C.c); C.st.sync(C.c['planning']); print(json.dumps({**{k: v for k, v in r.items() if not isinstance(v, list)}, 'missing_audio': len(r['missing_audio']), 'missing_lrc': len(r['missing_lrc']), 'backup_ids_not_in_public_catalog': r['backup_ids_not_in_public_catalog'][:40]}, indent=1)); return
    C = app.Core()
    if a[0] == 'next':
        for r in C.st.next_up(int(a[1]) if len(a) > 1 else 5): print(r['rank'], r['id'], '|', r['title'])
    elif a[0] == 'status':
        for s in C.songs()[:20]: print(f"{s['rank']:>3} {s['title'][:44]:<45} approved {s['ok']}/{s['n']}  waiting {s['sub']}  review {s['rev']}  blocked {s['blk']}")
    elif a[0] == 'add': print(json.dumps(C.w.take(a[1], a[2] if len(a) > 2 else None), indent=1))
    elif a[0] == 'build': print(json.dumps(C.build(a[1], a[2] if len(a) > 2 else 'draft'), indent=1))
    elif a[0] == 'slices':
        sb = C.storyboard(a[1]); its = [json.loads(r['data']) for r in C.st.rows("select data from items where song like ? and kind='clip' and live=1", a[1][:8] + '%')]
        print(assemble.slices(C.c, sb, its, scan.find(C.c)[a[1][:8]]['audio'], a[2] if len(a) > 2 else None), 'vocal slices written to media/audio')
    elif a[0] == 'videoforge': print(C.videoforge(a[1])['file'])
    elif a[0] == 'suno': r = songs.from_suno(C.c, a[1]); C.replan(); print(json.dumps(r, indent=1, ensure_ascii=False))
    elif a[0] == 'assets':
        L = scan.assets(C.c, [json.loads(r['data']) for r in C.st.rows('select data from items where live=1')]); print(sum(x['there'] for x in L), 'of', len(L), 'reference files found')
        for x in L: print('OK  ' if x['there'] else 'NEED', x['used'], x['path'])
    elif a[0] == 'bundle': print(bundle(C, a[1]))
def bundle(C, song):
    """A folder with everything one song needs, so any cloud or Linux machine can render it: python3 -m ccda --workspace . build SONG final"""
    song = song[:8]; d = pathlib.Path(C.c['root']) / 'bundles' / song; shutil.rmtree(d, ignore_errors=True); (d / 'media').mkdir(parents=True); ix = scan.find(C.c).get(song, {}); root = pathlib.Path(C.c['root'])
    shutil.copytree(config.APP / 'ccda', d / 'ccda', ignore=shutil.ignore_patterns('__pycache__')); (d / 'songs').mkdir()
    for k, p in ix.items(): shutil.copy2(p, d / 'songs' / f'song [{song}]{pathlib.Path(p).suffix}')
    x = next(q for q in json.loads((root / 'planning/MASTER_PRIORITY_QUEUE.json').read_text(encoding='utf-8')) if q['primary'].startswith(song)); (d / 'planning').mkdir(); (d / 'planning/MASTER_PRIORITY_QUEUE.json').write_text(json.dumps([x]), encoding='utf-8'); shutil.copytree(root / 'planning' / x['folder'], d / 'planning' / x['folder'])
    (d / 'planning/DREAMINA_QUEUE.jsonl').write_text(''.join(l for l in open(root / 'planning/DREAMINA_QUEUE.jsonl', encoding='utf-8') if json.loads(l)['song'].startswith(song)), encoding='utf-8'); (d / 'config.json').write_text(json.dumps({'audio_roots': [], 'downloads': []}))
    if (root / 'profile.json').exists(): shutil.copy2(root / 'profile.json', d)
    from .state import State
    s = State(d / 'production.db'); s.sync(d / 'planning'); n = 0
    for t in C.st.rows("select t.* from takes t join items i on i.id=t.item where t.state='approved' and i.kind='clip' and i.song like ?", song + '%'):
        f = d / 'media' / pathlib.Path(t['path']).name; shutil.copy2(t['path'], f); s.add_take(t['item'], 'media/' + f.name, t['sha'], t['phash'], t['score'], {}); s.approve(s.one('select id from takes where sha=?', t['sha'])['id']); n += 1
    return f'{d}  ({n} approved clips)'
main(sys.argv[1:])
