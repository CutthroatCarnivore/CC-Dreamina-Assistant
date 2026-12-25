"""Catalog: classify EDM, group takes of one song, score 0-100, rank. Pure data in, pure data out."""
import json, math, re, collections, datetime
from . import library as L

EDM = {'happy hardcore':1,'uk hardcore':1,'nightcore':1,'eurobeat':1,'eurodance':1,'j-core':1,'melodic hardcore':1,'gamer rave':1,'anime rave':1,'kawaii':.6,
 'hardstyle':.9,'rawstyle':.9,'trance':.9,'psytrance':.9,'psychedelic trance':.9,'dark psy':.9,'piano trance':.9,'uplifting trance':.9,'hardcore techno':.9,'industrial hardcore':.9,'speedcore':.9,'gabber':.9,'frenchcore':.9,
 'drum and bass':.9,'drum & bass':.9,'dnb':.9,'jungle':.8,'breakbeat':.7,'breakcore':.8,'dubstep':.9,'brostep':.9,'techno':.9,'house':.8,'electro-house':.9,'electro house':.9,'big room house':.9,'future bass':.9,
 'electroclash':.8,'edm':.9,'rave':.9,'christmas rave':.9,'hyperpop':.6,'glitch hardcore':.8,'chiptune':.7,'synthwave':.7,'electronic':.6,'ambient electronic':.6,'dance':.6,'electronic dance':.9,'electronic dance music':.9,'melodic techno':.9}
PRIORITY = lambda: L.P['priority_genres']
SEASON = {'christmas':('Christmas','12/01'),'merry':('Christmas','12/01'),'santa':('Christmas','12/01'),'xmas':('Christmas','12/01'),'halloween':('Halloween','10/10'),'valentine':("Valentine's Day",'02/07'),'new year':('New Year','12/26')}
NEG = re.compile(r'\b(?:no|not|without|avoid|zero|never)\s+[^,.;]*', re.I)

def genres(c):
    """Genre words from the public display tags; falls back to the style prompt with 'no X' phrases removed."""
    tags = [g.strip().lower() for g in (c.get('g') or '').split(',') if g.strip()]
    style = NEG.sub(' ', c.get('s') or '').lower().replace('electronic drums', '')
    tags = [t for t in tags if t != 'electronic drums']
    hit = {}
    for k, w in EDM.items():
        rx = re.compile(r'(?<![\w-])' + re.escape(k) + r'(?![\w-])')
        if any(rx.search(t) for t in tags): hit[k] = w
        elif not tags and rx.search(style): hit[k] = w * .9
        elif w >= .9 and rx.search(style): hit[k] = w * .7      # mentioned in the style prompt only
    if 'happy hardcore remix' in c['t'].lower(): hit['happy hardcore'] = 1
    return tags, hit

def bpm_of(c):
    m = re.search(r'(\d{2,3}(?:\.\d+)?)\s*(?:-\s*\d+\s*)?BPM', c.get('s') or '', re.I)
    v = float(m[1]) if m else None
    return v if v and 60 <= v <= 260 else None

def clean_title(t):
    t = re.sub(r'\(?\s*V6\.1 Remix\s*\)?', '', t, flags=re.I)
    t = re.sub(r'^\s*V\d+\s*-\s*', '', t)
    t = re.sub(r'\(\s*Version\s*\d+\s*\)', '', t, flags=re.I)
    t = re.sub(r'\((?:Remix)\)\s*$', '', t.strip())
    return re.sub(r'\s+', ' ', t).strip(' -')

def family_of(c):
    """Underlying song: the title without take, remix, voice, speed and provenance labels."""
    for r in L.P['same_song_albums']:                       # an album that is one song in many versions
        if any(r['album'] in a for a in c.get('al') or []): return r['song']
    t = clean_title(c['t'])
    t = re.sub(r'\[[^\]]*\]|【[^】]*】', ' ', t)
    t = re.sub(r'\([^)]*(?:remix|version|voice|speed|mix\b|collab beat|originally|demo|teaser|original|rework|instrumental|reimagined|20\d\d)[^)]*\)?', ' ', t, flags=re.I)
    t = re.split(r'\s+-\s+(?:\(?originally|instrumental' + ''.join('|' + re.escape(x) for x in L.P['credit_suffixes']) + ')', t, flags=re.I)[0]
    t = re.sub(r'^\s*\d+\.\s*', '', t); t = re.sub(r'\b2x speed\b|\bfeat\.?.*$', ' ', t, flags=re.I)
    t = re.sub(r"[^\w\s'&+/!?]", ' ', t).lower().replace('_', ' ')
    t = re.sub(r'\s+', ' ', t).strip(" '")
    return t or key_of(c)

def nice(t):
    t = re.sub(r'\[[^\w\]]*\]', ' ', t); t = re.sub(r'[\U0001F000-\U0001FAFF\u2600-\u27BF\u200d\ufe0f\u267e]+', ' ', t)
    return re.sub(r'\s+', ' ', t).strip(' -') or 'Untitled'

def key_of(c):
    t = re.sub(r"[^\w\s'&+/!?]", ' ', clean_title(c['t']).lower()); return re.sub(r'\s+', ' ', t).strip()

def slug(t):
    t = re.sub(r"[^\w\s-]", '', clean_title(t)); return re.sub(r'\s+', ' ', t).strip()[:70].strip()

def take_no(c):
    m = re.search(r'Version\s*(\d+)', c['t'], re.I); return int(m[1]) if m else 0

def build(raw, pins=None, today=None):
    """pins: [(song id, why)] in order. They stay on top whatever their genre is."""
    pins = pins or []; today = today or datetime.date.today(); pinfam = {}
    byid = {c['id'][:8]: c for c in raw}
    for i, (pid, why) in enumerate(pins):
        if pid in byid: pinfam[pid] = (i, why)
    fam = collections.OrderedDict(); skipped = []; related = collections.defaultdict(list)
    for c in raw:
        tags, hit = genres(c); best = max(hit.values(), default=0); human = not c.get('v')
        c = dict(c, edm=hit, edm_score=best, human=human, family=family_of(c), basis='genre tag' if any(k in t for t in tags for k in hit) else 'style prompt')
        if L.P['genre_filter'] == 'edm' and best < .6 and c['id'][:8] not in pinfam:
            skipped.append(dict(id=c['id'], title=c['t'], genres=c.get('g'), human=human)); related[c['family']].append(c['id']); continue
        fam.setdefault(c['family'], []).append(c)
    out = []
    for f, T in fam.items():
        pinned = [c for c in T if c['id'][:8] in pinfam]
        for p in pinned:                                   # a pinned non-EDM song is its own entry; its EDM remix keeps its own place
            same = [c for c in T if c['p'] and similar(c['p'], p['p']) and genres(c)[0][:1] == genres(p)[0][:1]]
            extra = [x for x in raw if x['id'] != p['id'] and family_of(x) == f and genres(x)[0][:1] == genres(p)[0][:1]]
            have = {c['id'] for c in same}
            same += [dict(x, edm={}, edm_score=0, human=False, family=f, basis='pinned') for x in extra if x['id'] not in have]
            T = [c for c in T if c['id'] not in {q['id'] for q in same}]
            s = finish(dict(title=clean_title(p['t']), family=f, takes=same), p['id']); s['pin'], s['pin_why'] = pinfam[p['id'][:8]]; out.append(s)
        buckets = []
        for c in T:                                        # one title can still hide two different songs
            for b in buckets:
                if not c['p'].strip() or not b[0]['p'].strip() or any(f == r['song'] for r in L.P['same_song_albums']) or similar(b[0]['p'], c['p'], .3): b.append(c); break
            else: buckets.append([c])
        for b in buckets: out.append(finish(dict(title=None, family=f, takes=b)))
    seen = collections.Counter()
    for s in out:
        s.setdefault('pin', None); s.setdefault('pin_why', None)
        s['related_non_edm'] = [i for i in related.get(s['family'], []) if i not in {t['id'] for t in s['takes']}]
        n = slug(s['title']) or s['primary'][:8]; seen[n.lower()] += 1
        s['slug'] = n if seen[n.lower()] == 1 else f"{n} [{s['primary'][:8]}]"
    pop = sorted(s['plays'] + 3 * s['likes'] for s in out)
    for s in out: score(s, pop, today)
    spread(out)
    out.sort(key=lambda s: (s['pin'] if s['pin'] is not None else 999, -s['score'], -s['genre_rank'], s['title']))
    r = 0
    for s in out:
        if s['status'] == 'released': s['rank'] = None
        else: r += 1; s['rank'] = r
    return out, skipped

def spread(out):
    """Lyric-based measures saturate, so rank them against the rest of the catalog instead of a fixed ceiling."""
    for k, lo, hi in (('visual', 9, 25), ('short_form', 7, 20)):
        v = sorted(s['raw_' + k] for s in out); n = max(1, len(v) - 1)
        for s in out:
            r = s.pop('raw_' + k); a = sum(x < r for x in v); b = sum(x <= r for x in v) - 1
            s['scores'][k] = round(lo + (hi - lo) * (a + b) / 2 / n, 1)
    for s in out: s['score'] = round(sum(s['scores'].values()), 1)

def similar(a, b, cut=.45):
    wa, wb = set(re.findall(r"\w+", a.lower())), set(re.findall(r"\w+", b.lower()))
    if not wa and not wb: return True
    return len(wa & wb) / max(1, len(wa | wb)) > cut

def strength(c):
    """Which version should get the video: people's plays and likes, priority genres, a preferred voice, then a full-length take."""
    PR = PRIORITY(); g = max((len(PR) - PR.index(k) for k, w in c['edm'].items() if k in PR and w >= .9), default=0)
    d = c['d'] or 0; t = c['t'].lower()
    return ((c['pl'] or 0) + 4 * (c['up'] or 0) + 2 * (c['cm'] or 0) + 1.2 * g + (3 if 150 <= d <= 300 else 0) + sum(v for k, v in L.P['prefer_title'].items() if k in t) - (8 if c['human'] else 0)
            - (6 if 'instrumental' in t or 'speed' in t else 0) - (25 if not c['p'].strip() else 0) - (60 if any(r.get('prefer') and r['prefer'] not in t and any(r['album'] in a for a in c['al']) for r in L.P['same_song_albums']) else 0))

def finish(s, force=None):
    T = s['takes']
    T.sort(key=lambda c: (c['id'] != force, -strength(c), take_no(c)))
    p = T[0]
    s['title'] = nice(s['title'] or clean_title(p['t']))
    edm = collections.Counter()
    for c in T:
        for k, w in c['edm'].items(): edm[k] = max(edm[k], w)
    g = [k for k, _ in edm.most_common()]
    s.update(primary=p['id'], primary_title=p['t'], lyrics=p['p'], style=p['s'], tags=p.get('g') or '', duration=p['d'], bpm=bpm_of(p), genres=g,
        hybrid=any(x in (p.get('g') or '').lower() for x in ('metal','rap','trap','hip-hop','core rap','hyphy')), albums=sorted({a for c in T for a in c['al']}), cover=p.get('im'),
        plays=sum(c['pl'] or 0 for c in T), likes=sum(c['up'] or 0 for c in T), comments=sum(c['cm'] or 0 for c in T), created=min(c['cr'] for c in T)[:10], explicit=any(c.get('x') for c in T))
    PR = PRIORITY(); s['genre_rank'] = max((len(PR) - PR.index(k) for k in g if k in PR and edm[k] >= .9), default=0)
    text = (s['title'] + ' ' + s['lyrics'] + ' ' + ' '.join(s['albums'])).lower()
    s['season'] = next((v for k, v in SEASON.items() if len(re.findall(r'\b' + k + r'\b', text)) >= (1 if k in s['title'].lower() else 3)), None)
    s['human'] = p['human']; s['arrangements'] = sorted({clean_title(c['t']) for c in T})
    return s

def score(s, pop, today):
    ly = s['lyrics']; words = re.findall(r"[^\W\d_']+", re.sub(r'\[[^\]]*\]', ' ', ly).lower()); W = max(1, len(words))
    secs = [x.lower() for x in re.findall(r'\[([^\]]+)\]', ly)]
    lines = [l.strip().lower() for l in ly.splitlines() if l.strip() and not l.strip().startswith('[')]
    rep = collections.Counter(lines); hook = max(rep.values(), default=0)
    hits = L.lexicon_hits(ly); envs = {h['env'] for h in hits if h.get('env')}
    pct = sum(x <= s['plays'] + 3 * s['likes'] for x in pop) / max(1, len(pop))
    d = s['duration'] or 0; b = s['bpm']
    # Musical quality (evidence only: nobody listened)
    m = 9 + 8 * pct + (3 if b and 140 <= b <= 190 else 1.5 if b else 0) + (3 if 150 <= d <= 270 else 1.5 if 120 <= d <= 330 else 0) + (2 if len(s['takes']) > 1 else 0)
    cnt = sum(len(h['rx'].findall(ly)) for h in hits)
    v = len({h['name'] for h in hits}) + 1.5 * len(envs) + 6 * min(1, cnt / W * 12) + .6 * len(set(secs)) + (0 if words else -6)
    f = 1.6 * min(hook, 8) + (3 if any(re.search('drop|breakdown|dance|break', x) for x in secs) else 0) + (3 if s['title'].lower().split(' (')[0][:18] in ' '.join(lines) else 0) \
        + (2 if d and d <= 240 else 0) + 1.2 * sum(bool(h.get('comedy')) for h in hits) + 12 * (1 - len(set(lines)) / max(1, len(lines))) + (0 if words else 3)
    s['raw_visual'] = v; s['raw_short_form'] = f
    ready = L.P['ready'].get(s['primary'][:8], 0)
    a = min(15, ready + (4 if s['cover'] else 0) + min(5, len(envs & L.HAVE_ENVS) * 1.7) + (3 if not L.collab_cast(s) else 1))
    r = min(10, max((w for k, w in L.P['album_relevance'].items() if any(k in x for x in s['albums'])), default=3) + min(3, s['genre_rank'] * .5))
    e = min(5, 5 * pct)
    s['scores'] = {k: round(x, 1) for k, x in dict(musical=min(25, m), visual=0, short_form=0, assets=a, release=r, engagement=e).items()}
    rel = L.P['released'].get(s['primary'][:8]) or next((L.P['released'][c['id'][:8]] for c in s['takes'] if c['id'][:8] in L.P['released']), None)
    s['status'] = 'released' if rel else 'planned'; s['released_url'] = rel
