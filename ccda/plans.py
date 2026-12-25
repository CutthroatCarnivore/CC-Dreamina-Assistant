"""Writes the planning library: catalog, master queue, one folder per song, shared asset queue, Dreamina queue."""
import shutil, json, csv, re, collections, datetime, pathlib
from . import catalog as C, library as L, story as S, prompts as P
NOTREF = lambda L: [k for k in L.STYLES if k not in ('real', L.ACTION)]
class _U(type(pathlib.Path())):
    def write_text(s, t): return pathlib.Path(s).open('w', encoding='utf-8', newline='\n').write(t)
    def read_text(s): return pathlib.Path(s).open(encoding='utf-8').read()
mmss = lambda t: f'{int(t // 60)}:{t % 60:04.1f}'

def code(s): return re.sub(r'[^A-Za-z0-9]', '', s['slug'].title())[:20] + '-' + s['primary'][:4]

def song_items(s, sb):
    """Every picture and clip this song needs, in submit order. Nothing is listed twice."""
    cd = code(s); items = []
    for sh in sb['shots']:
        if sh['reuse']: continue
        first = None; order = sh['styles'][::-1] if sh.get('name') in L.TWIN_FIRST else sh['styles']      # drawn frame first where it is already loaded
        for st in order:
            base = f"{cd}_{sh['key']}_{st}"; lf = f'{base}_look.png'; twin = first and first[1]
            pr, refs, neg = P.look(sh, st, twin)
            tab = (L.P['preloaded'].get(s['primary'][:8]) or {}).get(sh.get('name')) if st == L.ACTION else None
            items.append(dict(id=f'{base}_look', song=s['primary'], title=s['title'], shot=sh['key'], number=sh['id'], at=mmss(sh['start']), tier=sh['tier'], kind='look', style=st, prompt=pr, negative=neg, refs=refs, output=lf, needs=[f'{cd}_{sh["key"]}_{first[0]}_look'] if twin else [], loaded_in=tab, settings=P.settings('look')))
            au = f"audio/{cd}_{sh['key']}.mp3" if sh['sing'] else None
            pr, refs, neg = P.clip(sh, st, lf, au)
            items.append(dict(id=f'{base}_clip', song=s['primary'], title=s['title'], shot=sh['key'], number=sh['id'], at=mmss(sh['start']), tier=sh['tier'], kind='clip', style=st, prompt=pr, negative=neg, refs=refs, output=f'{base}_clip.mp4', needs=[f'{base}_look'], seconds=P.seconds(sh), audio=au, settings=dict(P.settings('clip'), seconds=P.seconds(sh))))
            first = first or (st, lf)
    items.sort(key=lambda i: not i.get('loaded_in'))
    return items

def env_needs(sb):
    n = collections.Counter()
    for sh in sb['shots']:
        if sh['env'] and not sh['reuse']:
            for st in sh['styles']:
                if not L.ENV_ASSETS.get(sh['env'], {}).get(st): n[(sh['env'], st)] += 1
    return n

def fence(t): return '```text\n' + t + '\n```'

def song_md(s, sb, items, today):
    D = s['duration']; looks = [i for i in items if i['kind'] == 'look']; clips = [i for i in items if i['kind'] == 'clip']; A = [i for i in items if i['tier'] == 'A']
    o = [f"# {s['title']}", '', f"**Priority:** {s['rank'] if s['rank'] else 'already released'}" + (f" ({s['pin_why']})" if s['pin_why'] else '') + f"  \n**Score:** {s['score']}/100  \n**Status:** {'RELEASED ' + (s['released_url'] or '') if s['status'] == 'released' else 'PLANNED, not generated'}", '']
    if s['season']: o += [f"> SEASONAL: {s['season'][0]}. Video should be finished by {s['season'][1]}.", '']
    o += ['## Song', '', '| | |', '|---|---|', f"| Version for the video | {s['primary_title']} |", f"| Song ID | `{s['primary']}` |", f"| Link | {'your own file' if s['takes'][0].get('v') == 'added' else 'https://suno.com/song/' + s['primary']} |", f"| Album | {'; '.join(s['albums']) or 'single'} |", f"| Genre | {s['tags'] or ', '.join(s['genres'])} |", f"| Length | {mmss(D)} |", f"| BPM | {sb['bpm']} ({sb['bpm_source']}) |", f"| Plays / likes, all versions | {s['plays']} / {s['likes']} |", f"| Timing source | {sb['timing']} |", '']
    if len(s['takes']) > 1:
        o += ['### All versions of this song', '', '| Song ID | Title | Length | Plays | Likes | Role |', '|---|---|---|---|---|---|']
        for t in s['takes']: o.append(f"| `{t['id']}` | {t['t'].replace('|', '/')} | {mmss(t['d'] or 0)} | {t['pl']} | {t['up']} | {'**video**' if t['id'] == s['primary'] else 'kept for later'} |")
        o.append('')
    if s['related_non_edm']: o += ['Related non-EDM versions: ' + ', '.join(f'`{i}`' for i in s['related_non_edm']), '']
    st = L.STYLES[sb['style']][0]
    o += ['## Direction', '', f"**Concept:** {sb['concept']}", '', f"**Emotional path:** {sb['arc']}", '', f"**Look:** {st} trading places with hyperrealistic. {sb['style_why']}", '', f"**Cast:** {', '.join(L.CHARACTERS[c]['name'] for c in sb['cast'])}", '', f"**Places:** {', '.join(L.ENVS[w][0] for w in sb['worlds'])}", '', f"**Planning depth:** {'Directed by hand for this song.' if sb['directed'] else 'Built from the lyrics by the assistant. Worth a creative pass before you submit.'}", '']
    V, I = L.MODELS['clip'], L.MODELS['look']; free = V['require_free']
    o += ['## Required Dreamina settings', '', '| | Pictures | Video clips |', '|---|---|---|', f"| Model | {I['model']} | **{V['model']}** |", f"| Mode | {I['tool']}, {I['images']} images | {V['tool']}, {V['mode']} |", f"| Shape | {I['aspect']}, {I['resolution']} | {V['aspect']}, {V['resolution']} |", '| Length | | 4 to 10 seconds, listed on each shot |'] + (['| Unlimited | **ON** | **ON** |', '| Price shown | **0/image** | **0** |'] if free else ['| Price | check it before you submit | check it before you submit |']) + ['']
    if free: o += [f"> WARNING: if the page shows any price other than 0, do not submit. If {V['model']} is missing under Unlimited, mark the shot BLOCKED. Never swap in another model." + (f"  \n> {L.P['verified_note']}" if L.P['verified_note'] else ''), '']
    o += ['## Song map', '', '| Part | Start | End | Treatment | Cut style |', '|---|---|---|---|---|']
    tr = {'intro':'Establish the place before the face','verse':'Close and personal, he raps to the lens','pre':'Everything starts to lift','chorus':'Biggest movement, real and drawn versions flip on the downbeat','post':'Crowd energy, short shots','break':'Footwork and impact, one idea per beat','bridge':'Stop moving, one honest picture','outro':'Let it breathe, land the last joke or look'}
    for x in sb['sections']: o.append(f"| {x['label']} | {mmss(x['t0'])} | {mmss(x['t1'])} | {tr[x['kind']]} | {S.TRANS[x['kind']]} |")
    o += ['', '## Storyboard', '']
    by = collections.defaultdict(list); [by[i['number']].append(i) for i in items]
    for sh in sb['shots']:
        o.append(f"### {sh['id']}  {mmss(sh['start'])} to {mmss(sh['end'])}  ({sh['section']})" + ('  **Tier A**' if sh['tier'] == 'A' and not sh['reuse'] else '')); o.append('')
        if sh['lyric']: o += [f"> {sh['lyric']}", '']
        if sh['reuse']: o += [f"Reuse the finished clips from **{sh['reuse']}**, starting on the other style. No new generation.", '']; continue
        o += [f"- **What happens:** {S_cap(P.fill(sh['act'], sh['cast'], 'drawn'))}", f"- **Place and light:** {L.ENVS[sh['env']][0] + ', ' + (sh['light'] or '') if sh['env'] else 'described in the scene'}", *([] if sh['expr'] == 'as written' else [f"- **Expression / pose:** {sh['expr']} / {sh['pose']}"]), f"- **Camera:** {sh['cam'] or 'described in the scene'}", f"- **Into the shot:** {sh['trans']}", f"- **Styles:** {' + '.join(L.STYLES[x][0] for x in sh['styles'])}" + (' (same frame in both, flip on the strongest beat)' if len(sh['styles']) > 1 else ''), f"- **Singing:** {'yes, lip sync to the vocal slice' if sh['sing'] else 'no'}", '']
        for i in by[sh['id']]:
            r = '; '.join(f"{n + 1}. {x['role']}: `{x['path']}`" for n, x in enumerate(i['refs']))
            o += [f"**{'Picture' if i['kind'] == 'look' else 'Clip, ' + str(i['seconds']) + ' seconds'}, {L.STYLES[i['style']][0]}** → `{i['output']}`" + (f"  (already loaded in your {i['loaded_in']} tab)" if i.get('loaded_in') else ''), '', fence(i['prompt']), '', f"References in order: {r}", '', f"Avoid: {i['negative']}", '']
    o += ['## Continuity rules', ''] + [f"- {L.CHARACTERS[c]['name']}: {L.CHARACTERS[c]['always']}" for c in sb['cast'] if L.CHARACTERS[c]['always']] + [f"- {L.CHARACTERS[c]['name']} is always hand-drawn, including next to real people." for c in sb['cast'] if L.CHARACTERS[c]['drawn_only']] + ['- Outfits do not change inside a song unless a shot says so.', '- Two versions of one shot share the same pose, camera and light.', '- Original characters only. No text or logos inside the picture.', '']
    br = [f"- `{p}`: {d}" for p, e, d in L.BROLL if e in sb['worlds'] or e == 'rave']
    o += ['## Reusable B-roll', ''] + (br or ['- None of the finished clips fit this song.']) + ['', '## Vertical cuts', '']
    for h in S.highlights(sb, D): o.append(f"- **{h['name']}:** {mmss(h['start'])} to {mmss(h['end'])}, {h['why']}. 9:16, keep his face in the middle third.")
    o += ['', '## Assembly', '', f'1. In the assistant, open **{s["title"]}** and approve the takes.', '2. Press **Make video**. Cuts land on the measured beats, real and drawn versions flip with a white flash, singing shots stay locked to their vocal slice.', '3. Watch it once start to finish, mark any weak shot **Redo**, and press **Make video** again. Only changed shots are rendered again.', '', '## Generation estimate', '', '| | Everything | Tier A only |', '|---|---|---|', f"| Picture submissions | {len(looks)} | {sum(i['kind'] == 'look' for i in A)} |", f"| Clip submissions | {len(clips)} | {sum(i['kind'] == 'clip' for i in A)} |", f"| Seconds of video | {sum(i['seconds'] for i in clips)} | {sum(i['seconds'] for i in A if i['kind'] == 'clip')} |", '']
    en = env_needs(sb); o += ['## Missing assets', ''] + ([f"- Location picture: {L.ENVS[e][0]}, {L.STYLES[x][0]} (used in {n} shots)" for (e, x), n in sorted(en.items())] or ['- No location pictures missing.'])
    if sb['style'] in NOTREF(L): o.append(f"- Style reference for {st}: check your library, otherwise it is in the shared asset queue.")
    for c in sb['cast']:
        if not L.CHARACTERS[c]['refs'].get('drawn'): o.append(f"- Character sheet: {L.CHARACTERS[c]['name']}")
    if sb['timing'].startswith('EST'): o.append('- Real timing: needs the audio file and timed lyrics (.lrc).')
    o += ['', '## Checklist', '', '- [ ] Audio and timed lyrics matched, songs refreshed', '- [ ] Shared locations and style references ready', '- [ ] Tier A pictures approved', '- [ ] Tier A clips approved', '- [ ] Remaining pictures and clips approved', '- [ ] Full video assembled and watched', '- [ ] Vertical cuts exported', '- [ ] Published', '', f"_Planned {today}.{' ' + L.P['credit'] if L.P['credit'] else ''}_", '']
    return '\n'.join(o)

def S_cap(t): return t[:1].upper() + t[1:]

def write(root, raw, treatments, today=None, lrc_for=None, beats_for=None, only=None, keep_for=None):
    today = today or datetime.date.today(); ds = today.strftime('%m/%d/%Y'); root = _U(root); shutil.rmtree(root / 'songs', ignore_errors=True) if only is None else None; (root / 'songs').mkdir(parents=True, exist_ok=True)
    songs, skipped = C.build(raw, [tuple(x) for x in L.P['pins']], today); allitems = []; env = collections.Counter(); envs = collections.defaultdict(set); rows = []; sheets = collections.Counter(); styles = collections.Counter()
    for s in songs:
        sb = S.storyboard(s, treatments.get(s['primary'][:8]), lrc_for(s) if lrc_for else None, beats_for(s) if beats_for else None, keep_for(s) if keep_for else None)
        items = song_items(s, sb); s['directed'] = sb['directed']; s['video_style'] = sb['style']; s['folder'] = f"songs/{(str(s['rank']).zfill(3) if s['rank'] else 'released')} - {s['slug']}"
        s['counts'] = dict(looks=sum(i['kind'] == 'look' for i in items), clips=sum(i['kind'] == 'clip' for i in items), seconds=sum(i.get('seconds', 0) for i in items), a_looks=sum(i['kind'] == 'look' and i['tier'] == 'A' for i in items), a_clips=sum(i['kind'] == 'clip' and i['tier'] == 'A' for i in items), shots=len(sb['shots']), reused=sum(bool(x['reuse']) for x in sb['shots']))
        s['timing'] = sb['timing']; s['missing_envs'] = len(env_needs(sb))
        if s['status'] != 'released':
            allitems += [dict(i, rank=s['rank']) for i in items]
            for (e, x), n in env_needs(sb).items(): env[(e, x)] += n; envs[(e, x)].add(s['title'])
            for c in sb['cast']:
                if not L.CHARACTERS[c]['refs'].get('drawn'): sheets[c] += 1
            if sb['style'] in NOTREF(L): styles[sb['style']] += 1
        if only is None or s['primary'][:8] in only:
            d = root / s['folder']; d.mkdir(parents=True, exist_ok=True)
            (d / 'PRODUCTION PLAN.md').write_text(song_md(s, sb, items, ds)); (d / 'storyboard.json').write_text(json.dumps(sb, ensure_ascii=False, indent=1)); (d / 'dreamina_queue.json').write_text(json.dumps(items, ensure_ascii=False, indent=1))
    active = [s for s in songs if s['status'] != 'released']; keep = lambda s: {k: v for k, v in s.items() if k not in ('takes', 'lyrics', 'style')} | {'takes': [dict(id=t['id'], title=t['t'], duration=t['d'], plays=t['pl'], likes=t['up'], model=t['v'] or 'human-made original', genre_basis=t['basis']) for t in s['takes']]}
    (root / 'MASTER_PRIORITY_QUEUE.json').write_text(json.dumps([keep(s) for s in songs], ensure_ascii=False, indent=1))
    (root / 'SKIPPED_NON_EDM.json').write_text(json.dumps(skipped, ensure_ascii=False, indent=1))
    with open(root / 'CATALOG.csv', 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f); w.writerow(['suno_id','title','model','edm','underlying_song','role','rank','genres','length_s','plays','likes','albums','url']); inedm = {}
        for s in songs:
            for t in s['takes']: inedm[t['id']] = (s, 'video' if t['id'] == s['primary'] else 'alternate')
        for c in raw:
            s, role = inedm.get(c['id'], (None, ''))
            w.writerow([c['id'], c['t'], c['v'] or 'human-made', 'yes' if s else 'no', s['title'] if s else C.nice(C.clean_title(c['t'])), role, (s['rank'] or 'released') if s else '', c.get('g') or '', round(c['d'] or 0, 1), c['pl'], c['up'], '; '.join(c['al']), ('https://suno.com/song/' + c['id']) if c.get('v') != 'added' else ''])
    with open(root / 'DREAMINA_QUEUE.jsonl', 'w', encoding='utf-8') as f:
        for i in allitems: f.write(json.dumps(i, ensure_ascii=False) + '\n')
    assets = asset_queue(env, envs, sheets, styles); (root / 'SHARED_ASSET_QUEUE.json').write_text(json.dumps(assets, ensure_ascii=False, indent=1)); (root / 'SHARED_ASSET_QUEUE.md').write_text(asset_md(assets, ds))
    st = stats(raw, songs, active, skipped, allitems, assets); (root / 'STATS.json').write_text(json.dumps(st, indent=1)); (root / 'MASTER_PRIORITY_QUEUE.md').write_text(master_md(songs, active, st, ds)); (root / 'DREAMINA QUEUE - TOP 10.md').write_text(top_queue(active[:10], root, ds))
    return songs, st

def asset_queue(env, envs, sheets, styles):
    out = []
    for c, n in sheets.items():
        ch = L.CHARACTERS[c]; out.append(dict(id=f'SHEET {ch["name"]}', kind='character sheet', songs=n, path=f'{L.PACK}/NEEDED {ch["name"]} sheet.png', note='Check your character sheet library first.', prompt=f"{L.STYLES[L.ACTION][1].replace(' in exactly the art style of the style picture','')} Character sheet of {ch['drawn']}. Waist-up portrait on the left, full-body standing view on the right, plain light grey background. Adult. No text, no logos."))
    for s, n in styles.items(): out.append(dict(id=f'STYLE {s}', kind='style reference', songs=n, path=f'{L.PACK}/STYLE {s}.png', note='Check your library for an approved picture in this style first.', prompt=f"{L.STYLES[s][1]} {cap1(L.CHARACTERS[L.LEAD]['drawn'])}, standing on a rain-soaked street at night, medium-wide, confident. Original character, no text, no logos."))
    for (e, s), n in sorted(env.items(), key=lambda x: -x[1]):
        out.append(dict(id=f'ENV {e} {s}', kind='location', songs=len(envs[(e, s)]), shots=n, path=f'{L.PACK}/ENV {e} {s}.png', prompt=f"{L.STYLES[s][1].replace(' in exactly the art style of the style picture','')} Empty location with no people: {L.ENVS[e][1]}. Light: {L.ENVS[e][2]}. Wide 16:9 establishing frame at eye level with clear floor space in the middle. No text, no readable signs, no logos.", note='Redraw from the realistic one with the same composition.' if s != 'real' else ''))
    return out
def cap1(t): return t[:1].upper() + t[1:]

def asset_md(a, ds):
    o = ['# Shared asset queue', '', f'Make each of these once. Every song that needs it uses the same file. Updated {ds}.', '', f"Settings: {L.MODELS['look']['model']}, 16:9, {L.MODELS['look']['resolution']}, 3 images.", '', '| # | Asset | Used by | Save as |', '|---|---|---|---|']
    for i, x in enumerate(a, 1): o.append(f"| {i} | {x['id']} | {x['songs']} songs | `{x['path']}` |")
    for i, x in enumerate(a, 1): o += ['', f"## {i}. {x['id']}", '', *( [x['note'], ''] if x.get('note') else []), fence(x['prompt'])]
    return '\n'.join(o) + '\n'

def stats(raw, songs, active, skipped, items, assets):
    c = [i for i in items if i['kind'] == 'clip']; sec = sum(i['seconds'] for i in c); T = [t for s in songs for t in s['takes']]
    edmT = [t for t in T if t['edm_score'] >= .6]
    return dict(catalog_found=len(raw), catalog_listed=L.P['catalog_listed'] or len(raw), edm_tracks=len(edmT), edm_v61=sum(not t['human'] for t in edmT), edm_human_originals=sum(t['human'] for t in edmT), unique_edm_songs=sum(any(t['edm_score'] >= .6 for t in s['takes']) for s in songs), pinned_non_edm_songs=sum(not any(t['edm_score'] >= .6 for t in s['takes']) for s in songs), alternate_versions=len(T) - len(songs), released=len(songs) - len(active), songs_to_make=len(active), directed_by_hand=sum(s['directed'] for s in active), plans_from_lyrics=sum(not s['directed'] for s in active),
        songs_with_real_timing=sum(s['timing'].startswith('LRC') for s in active), non_edm_tracks=len(skipped), picture_submissions=len(items) - len(c), clip_submissions=len(c), clip_seconds=sec, tier_a_pictures=sum(i['kind'] == 'look' and i['tier'] == 'A' for i in items), tier_a_clips=sum(i['tier'] == 'A' for i in c), shared_assets_missing=len(assets), locations_missing=sum(a['kind'] == 'location' for a in assets), seasonal=sum(bool(s['season']) for s in active), hours_low=round(sec / 5 * 4 / 60), hours_high=round(sec / 5 * 14 / 60))

def master_md(songs, active, st, ds):
    o = ['# Master priority queue', '', f"{L.P['artist'] or 'Your'} music videos. Updated {ds}.", '', 'Order: ' + (', then '.join(s['title'] for s in active if s['pin'] is not None) + ', then ' if any(s['pin'] is not None for s in active) else '') + f"by score. Every video uses **{L.MODELS['clip']['model']}**{' with Unlimited on' if L.MODELS['clip']['require_free'] else ''}. Submitting is always done by hand.", '', '## Numbers', '', '| | |', '|---|---|']
    lab = dict(catalog_found='Public songs scanned', catalog_listed='Songs the source says you have', edm_tracks='EDM tracks, all versions', edm_v61='of those, AI-assisted', edm_human_originals='of those, non-AI originals', unique_edm_songs='Unique EDM songs', alternate_versions='Alternate versions kept', released='Songs that already have a video', songs_to_make='Songs left to make', directed_by_hand='Storyboards directed by hand', plans_from_lyrics='Storyboards built from lyrics', songs_with_real_timing='Songs with real LRC timing', picture_submissions='Picture submissions for everything', clip_submissions='Clip submissions for everything', tier_a_clips='Clip submissions, Tier A only', shared_assets_missing='Shared assets to make once', seasonal='Seasonal songs')
    o += [f'| {v} | {st[k]:,} |' for k, v in lab.items()]
    o += ['', '## Queue', '', '| # | Song | Score | Music | Story | Shorts | Assets | Release | Fans | Style | Plan | Clips (Tier A) |', '|---|---|---|---|---|---|---|---|---|---|---|---|']
    for s in active:
        c = s['scores']; o.append(f"| {s['rank']} | [{s['title'].replace('|','/').replace('[','(').replace(']',')')}](<{s['folder']}/PRODUCTION PLAN.md>) | {s['score']} | {c['musical']} | {c['visual']} | {c['short_form']} | {c['assets']} | {c['release']} | {c['engagement']} | {L.STYLES[s['video_style']][0]} | {'directed' if s['directed'] else 'from lyrics'} | {s['counts']['clips']} ({s['counts']['a_clips']}) |")
    o += ['', '## Seasonal deadlines', '', '| Song | Season | Finish by | Rank |', '|---|---|---|---|'] + [f"| {s['title']} | {s['season'][0]} | {s['season'][1]} | {s['rank']} |" for s in active if s['season']]
    o += ['', '## Already released', ''] + [f"- {s['title']}: {s['released_url']}" for s in songs if s['status'] == 'released']
    o += ['', '## How the score works', '', 'Musical quality 25, visual storytelling 25, short-form potential 20, asset readiness 15, release relevance 10, audience engagement 5.', '', '- **Musical quality is estimated** from plays, likes, tempo, length and genre. No software listened to the songs for this.', '- Story and shorts scores compare the lyrics of every song with each other.', '- To move a song by hand, add its ID to `pins` in `profile.json`. Pins stay on top in the order listed.', '']
    return '\n'.join(o)

def top_queue(top, root, ds):
    o = ['# Dreamina queue: top 10 songs', '', f'Tier A shots only, in submit order. Updated {ds}. The full queue is in `DREAMINA_QUEUE.jsonl`.', '', f"> {L.MODELS['clip']['model']} or {L.MODELS['look']['model']} only.{' Unlimited ON. The price must show 0. Anything else: stop.' if L.MODELS['clip']['require_free'] else ''}", '']
    for s in top:
        items = json.loads((root / s['folder'] / 'dreamina_queue.json').read_text()); o += [f"## {s['rank']}. {s['title']}", '']
        for i in [x for x in items if x['tier'] == 'A']:
            o += [f"### {i['id']}" + (f" (loaded in your {i['loaded_in']} tab)" if i.get('loaded_in') else ''), '', f"{i['settings']['model']}, {i['settings']['aspect']}, {i['settings']['resolution']}" + (f", {i['seconds']} seconds" if i['kind'] == 'clip' else ', 3 images') + f". Save as `{i['output']}`." + (f" Needs `{i['needs'][0]}` approved first." if i['needs'] else ''), '', 'Pictures in order: ' + '; '.join(f"{n + 1}. `{r['path'].rsplit('/', 1)[-1]}`" for n, r in enumerate(i['refs'])), '', fence(i['prompt']), '']
    return '\n'.join(o)
