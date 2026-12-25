"""Song -> sections -> beat-snapped shots. Uses the real LRC when there is one, an estimate when there is not."""
import re, math, hashlib, collections
from . import library as L
MIN, MAX = 4, 10                                   # Seedance 2.5 clip lengths this project uses, seconds
DEFAULT_BPM = {'happy hardcore':172,'nightcore':170,'eurobeat':160,'eurodance':150,'hardstyle':155,'trance':140,'psychedelic trance':145,'dark psy':150,'dubstep':140,'brostep':145,'hardcore techno':180}
KINDS = [('intro','intro'),('pre','pre-?chorus|build|lift|rise'),('post','post-?chorus|hook|chant|gang'),('chorus','chorus|refrain|drop\\b'),('break','breakdown|break|instrumental|solo|dance|riff|interlude'),('bridge','bridge|middle'),('verse','verse|rap|spoken'),('outro','outro|end|coda|tag')]
TARGET = dict(intro=6, verse=7, pre=6, chorus=6, post=5, **{'break':5}, bridge=7, outro=7)

def kind_of(label):
    l = label.lower().strip()
    if re.fullmatch(r'end\.?', l): return None
    for k, rx in KINDS:
        if re.search(rx, l): return k
    return 'verse'

def sections(lyrics):
    out = []; cur = None
    if max((len(l) for l in lyrics.splitlines()), default=0) > 220: lyrics = ''      # a song description pasted in the lyric box, not lyrics
    for raw in lyrics.splitlines():
        t = raw.strip()
        if not t: continue
        m = re.fullmatch(r'\[([^\]]+)\]?:?', t)
        if m:
            k = kind_of(m[1])
            if k is None: cur = None; continue
            cur = dict(kind=k, label=m[1].split(',')[0].strip(), notes=m[1], lines=[]); out.append(cur); continue
        t = re.sub(r'\[[^\]]*\]', '', t).strip()
        if not re.search(r'\w', t): continue
        if cur is None: cur = dict(kind='verse', label='Verse', notes='', lines=[]); out.append(cur)
        cur['lines'].append(dict(text=t))
    if not out: out = [dict(kind=k, label=k.title(), notes='', lines=[]) for k in ('intro','verse','pre','chorus','break','bridge','chorus','outro')]
    return out

def parse_lrc(text):
    rows = []
    for l in text.splitlines():
        st = re.findall(r'\[(\d+):(\d+(?:\.\d+)?)\]', l); body = re.sub(r'\[\d+:[\d.]+\]|<\d+:[\d.]+>', '', l).strip()
        for m, s in st: rows.append((int(m) * 60 + float(s), body))
    return sorted((a, b) for a, b in rows if b and not re.fullmatch(r'\[[^\]]*\]', b))

def norm(t): return re.sub(r'\W+', ' ', t.lower()).strip()

def timing(song, lrc=None, beats=None):
    """Adds t0/t1 to every section and line. Returns (sections, beat grid, bpm, source)."""
    S = sections(song['lyrics']); D = float(song['duration']); bpm = song.get('bpm')
    bsrc = 'style prompt'
    if not bpm: bpm = next((DEFAULT_BPM[g] for g in song.get('genres', []) if g in DEFAULT_BPM), 160); bsrc = 'genre default'
    if beats is not None and len(beats) > 8: grid = [float(b) for b in beats]; d = sorted(b - a for a, b in zip(grid, grid[1:])); bpm = round(60 / d[len(d)//2], 2); bsrc = 'measured from audio'
    else: grid = [i * 60 / bpm for i in range(int(D * bpm / 60) + 1)]
    lines = [l for s in S for l in s['lines']]
    rows = parse_lrc(lrc) if lrc else []
    hit = 0
    if rows:
        i = 0
        for l in lines:                                              # walk both lists in order
            want = set(norm(l['text']).split())
            best = None
            for j in range(i, min(len(rows), i + 14)):
                got = set(norm(rows[j][1]).split()); r = len(want & got) / max(1, len(want | got))
                if r > .5 and (best is None or r > best[0] + .15): best = (r, j)
            if best: l['t0'] = rows[best[1]][0]; i = best[1] + 1; hit += 1
    if lines and hit >= .6 * len(lines): src = f'LRC ({hit}/{len(lines)} lines matched)'
    else:
        src = 'ESTIMATED from tempo and lyrics. Timed lyrics (.lrc) make it exact.'
        bar = 240 / bpm; fixed = 0
        for s in S:
            if not s['lines']:
                m = re.search(r'(\d+)\s*bars?', s['notes']); s['fix'] = bar * (int(m[1]) if m else {'intro':8,'break':16}.get(s['kind'], 8)); fixed += s['fix']
            else: s['fix'] = bar * (8 if s['kind'] == 'intro' else 2 if s['kind'] in ('chorus','bridge') else 1); fixed += s['fix']
        w = [max(3, len(l['text'].split())) + 2 for l in lines]; T = sum(w) or 1
        if fixed > .55 * D or not lines:
            k = (.55 * D if lines else D) / fixed
            for s in S: s['fix'] *= k
            fixed = sum(s['fix'] for s in S)
        rate = (D - fixed) / T if lines else 0; t = 0; q = iter(w)
        for s in S:
            s['t0'] = t; t += s['fix']
            for l in s['lines']: l['t0'] = t; t += next(q) * rate
            s['t1'] = t
    # fill gaps left by lines the LRC missed, then section edges
    if src.startswith('LRC'):
        known = [(i, l['t0']) for i, l in enumerate(lines) if 't0' in l]; known = [(-1, 0.0)] + known + [(len(lines), D)]
        for (a, ta), (b, tb) in zip(known, known[1:]):
            for i in range(a + 1, b): lines[i]['t0'] = ta + (tb - ta) * (i - a) / (b - a)
        t = 0
        for i, s in enumerate(S):
            nxt = next((x['lines'][0]['t0'] for x in S[i+1:] if x['lines']), D)
            empt = next((n for n, x in enumerate(S[i+1:]) if x['lines']), len(S) - i - 1)
            if s['lines']:
                s['t0'] = t; last = s['lines'][-1]['t0']; end = nxt if not empt else min(nxt, last + 5)
            else: s['t0'] = t; end = t + (nxt - t) / (empt + 1)
            s['t1'] = t = max(end, t)
    S[-1]['t1'] = D
    S = [s for s in S if s['t1'] - s['t0'] > .4]
    return S, grid, bpm, src, bsrc

def snap(t, grid, D):
    if t <= .3: return 0.0
    if t >= D - .5: return D
    import bisect
    i = bisect.bisect(grid, t); c = [grid[j] for j in (i - 1, i) if 0 <= j < len(grid)]
    return min(c, key=lambda g: abs(g - t)) if c else t

CAMS = {'intro':['slow aerial push-in','slow dolly forward from wide to medium','static wide with drifting haze'],'verse':['medium close-up, gentle handheld push-in','side-on tracking shot at walking pace','over-the-shoulder shot that swings to his face','low angle medium shot, slow orbit'],
 'pre':['slow push-in that speeds up into the last beat','camera rises around him in a half circle','tight close-up, slight handheld shake'],'chorus':['low angle wide shot with a fast push-in on the downbeat','fast orbit around the action','whip-pan into a medium shot','crane up from ground level to a wide hero shot'],
 'post':['crash zoom on the shout','handheld crowd-level shot'],'break':['violent handheld, one move per beat','ground-level tracking shot racing backward','spinning overhead shot'],'bridge':['very slow push-in, almost still','slow pull-back that leaves him small in the frame','side-on two-shot, barely moving'],'outro':['slow pull-back and tilt up to the sky','static close-up held until the last note']}
TRANS = {'intro':'fade in from black','verse':'hard cut on the beat','pre':'match cut on movement','chorus':'white flash on the downbeat, real/style flip','post':'smash cut','break':'one-beat cuts with impact flashes','bridge':'soft cut on the bar line','outro':'fade to black on the last note'}
FALL = { # used only when a lyric gives no picture: (expression, pose, action)
 'intro':[('calm','back to camera','{A} walks into frame from behind as the place slowly lights up around him'),('waiting','standing still','dust drifts through the light until {A} lifts his head on the first kick'),('locked in','tying his laces','{A} finishes tying one shoe, stands up and rolls his shoulders')],
 'verse':[('sly','leaning on a wall','{A} raps straight into the lens like he is telling one person a secret'),('confident','walking toward camera','{A} walks and raps while the background changes color with each line'),('thoughtful','sitting on a step','{A} taps the rhythm on his knee and small lights answer each tap'),('smirking','hands in pockets','{A} circles the camera slowly, never breaking eye contact')],
 'pre':[('building','fists closing','the ground hums, loose objects start to float and {A} closes his fists as light climbs his arms'),('breathless','running upward','{A} runs up a staircase that builds itself one step ahead of him')],
 'chorus':[('euphoric','arm to the sky','{A} throws an arm up and a ring of colored light bursts across the whole place'),('roaring','bent over the mic','{A} belts into a hanging microphone while everything around him lifts off the floor'),('wild joy','mid-air','{A} leaps in slow motion through a burst of sparks and lands exactly on the beat'),('fearless','leaning into the wind','{A} leans into a wall of wind and light with his jacket whipping')],
 'post':[('shouting','pumping a fist','{A} shouts along with the crowd, everyone hitting the same beat'),('grinning','pointing at camera','{A} points at the lens on every shout, the frame jolting each time')],
 'break':[('fierce','fast footwork','{A} hammers rapid alternating footwork, each step firing a shockwave'),('possessed','headbanging','{A} spins and strikes on every kick in bursts of strobe light'),('focused','dodging','{A} slips through a hail of glowing shards in slow motion, then snaps back to full speed'),('charged','sliding low','{A} slides on his knees under a sweeping beam of light and pops up on the beat'),('explosive','jumping','{A} jumps, tucks and stomps down hard, and the floor lights up in rings'),('hypnotic','arms spread','{A} turns slowly in the middle while everything around him races at triple speed'),('playful','spinning','{A} spins into a freeze on one hand, sneakers glowing'),('relentless','sprinting','{A} sprints toward the camera while the place falls apart and rebuilds behind him')],
 'bridge':[('open','sitting alone','{A} sits down in one pool of light and says the line quietly, looking just past the lens'),('raw','eyes closed','{A} breathes out, and the light dims with him until only his outline is left')],
 'outro':[('at peace','walking away','{A} walks off smiling as the lights go out one by one behind him'),('content','looking up','{A} looks up, laughs once, and the picture holds')]}
SCREAM = re.compile(r'scream|triumphant|distorted|thrash', re.I)

def rnd(seed, n): return int(hashlib.md5(seed.encode()).hexdigest(), 16) % max(1, n)

def main_style(song):
    g = ' '.join(song.get('genres', [])); hits = L.lexicon_hits(song['title'] + '\n' + song['lyrics']); W = collections.Counter()
    for h in hits:
        n = len(h['rx'].findall(song['lyrics']))
        if h.get('comedy'): W['cartoon'] += n
        if h['name'] in ('fight','fly','run','crown','wolf','space','chain'): W[L.ACTION] += n * 1.3
        if h['name'] in ('ghost','swamp','hater','gun','money'): W['comic'] += n * 1.5
        if h['name'] in ('drive','moon','home','kiss','heart','phone','rain','hold','choose'): W['citypop'] += n
        if h['name'] in ('letter','cry','mirror','movie','morning'): W['riso'] += n * 1.2
    if re.search('dark psy|psychedelic|brostep|dubstep|industrial|rawstyle', g): W['comic'] += 9
    if re.search('anime rave|gamer rave|j-core|nightcore', g): W[L.ACTION] += 5
    if re.search('kawaii', g): W['cartoon'] += 4
    if re.search('eurodance|eurobeat|piano trance', g): W['citypop'] += 4
    if L.P['main_style'] != 'auto': return L.P['main_style'], 'Your chosen style.'
    if not W: return L.ACTION, 'High-energy electronic song with no strong lyric theme, so it takes the style that reads best at speed.'
    s = W.most_common(1)[0][0]
    if L.P['main_style'] != 'auto': return L.P['main_style'], 'Your chosen style.'
    why = {L.ACTION:'Power, speed and confrontation in the lyrics want auras, impact frames and flight.','citypop':'Night drives, home and romance in the lyrics sit naturally in warm neon city light.','cartoon':'The jokes land harder with squash, stretch and big faces.','comic':'Dark or confrontational writing needs heavy shadow and a limited palette.','riso':'Memory and heartbreak suit a handmade, imperfect print look.'}[s]
    return s, why

def cast_for(song):
    c = L.collab_cast(song)
    if c: return [L.LEAD, c]
    if re.search(r"\b(she|her|girl|we|us|you're my|baby|together|both of us)\b", song['lyrics'], re.I): return [L.LEAD] + ([L.PARTNER] if L.PARTNER else [])
    return [L.LEAD] + ([L.DOUBLE] if L.DOUBLE else []) if re.search(r'\b(myself|mirror|the real me|both sides)\b', song['lyrics'], re.I) else [L.LEAD]

def storyboard(song, treat=None, lrc=None, beats=None, keep=None):
    treat = treat or {}; D = float(song['duration']); S, grid, bpm, src, bsrc = timing(song, lrc, beats)
    style, why = main_style(song); style = treat.get('style', style); why = treat.get('why', why)
    cast = treat.get('cast') or cast_for(song); B2 = cast[1] if len(cast) > 1 else None
    hits = L.lexicon_hits(song['title'] + '\n' + song['lyrics']); cnt = collections.Counter({h['env']: len(h['rx'].findall(song['lyrics'])) for h in hits})
    worlds = treat.get('worlds') or [e for e, _ in cnt.most_common(4)] or ['rave','city','void']
    if len(worlds) < 3: worlds = worlds + [w for w in ('rave','rooftop','void') if w not in worlds][:3 - len(worlds)]
    beatsT = [dict(b) for b in treat.get('beats', [])]; used = set(); shots = []; memo = {}; seen_env = 0; lastfall = {}
    nchor = sum(s['kind'] == 'chorus' for s in S); ci = 0; order = collections.Counter()
    for si, s in enumerate(S):
        k = s['kind']; order[k] += 1
        if k == 'chorus': ci += 1
        a, b = snap(s['t0'], grid, D), snap(s['t1'], grid, D)
        if b - a < 1.6 and shots and b - shots[-1]['start'] < MAX - .2: shots[-1]['end'] = b; continue
        n = max(1, round((b - a) / TARGET[k])); n = max(n, math.ceil((b - a) / MAX)); 
        while n > 1 and (b - a) / n < 3.2: n -= 1
        own = [q for j, q in enumerate(beatsT) if ('b', j) not in used and q['on'].startswith('@') and fits(q, s, order[k], '')]      # section-level scenes each get a slot
        lh = {}                                                                                                                 # lines that own a directed scene
        for l in s['lines']:
            for j, q in enumerate(beatsT):
                if ('b', j) not in used and j not in lh and not q['on'].startswith('@') and fits(q, s, 0, l['text']): lh[j] = l['t0']; break
        n = min(max(n, len(own)), max(1, int((b - a) / 2.4)))
        cuts = [a] + [None] * (n - 1) + [b]
        starts = [l['t0'] for l in s['lines']]
        for i in range(1, n):
            want = a + (b - a) * i / n; near = min(starts, key=lambda x: abs(x - want), default=want)
            cuts[i] = snap(near if abs(near - want) < 2.2 else want, grid, D)
        cuts = [c for i, c in enumerate(cuts) if i == 0 or c - cuts[i-1] > 1.5 or i == len(cuts) - 1]
        for t in sorted(set(lh.values())):                                   # two scenes inside one shot: cut between them
            c = snap(t, grid, D); j = max(i for i, v in enumerate(cuts) if v <= c + .01) if c >= a else 0
            if j + 1 < len(cuts) and c - cuts[j] >= 2.2 and cuts[j+1] - c >= 2.2 and any(cuts[j] - .05 <= o < c - .05 for o in lh.values()): cuts.insert(j + 1, c)
        i = 0
        while i < len(cuts) - 1:                                            # nothing longer than one Seedance clip
            if cuts[i+1] - cuts[i] > MAX - .2: cuts.insert(i + 1, snap((cuts[i] + cuts[i+1]) / 2, grid, D))
            else: i += 1
        for i, (x, y) in enumerate(zip(cuts, cuts[1:])):
            if y - x < .3: continue
            ln = [l['text'] for l in s['lines'] if x - .05 <= l['t0'] < y - .05]; text = ' / '.join(ln)
            final = k == 'chorus' and ci == nchor and nchor > 1; key = (k, norm(text)) if text else None
            sh = dict(id=f'S{len(shots)+1:02d}', start=round(x, 3), end=round(y, 3), section=s['label'], kind=k, lyric=text, reuse=None)
            shots.append(sh)
            if key and key in memo and not (final and i % 2 == 0) and k != 'verse':
                sh['reuse'] = memo[key]; src_s = next(q for q in shots if q['id'] == memo[key])
                for f in ('name','env','expr','pose','act','cast','cam','light','sing','styles','source'): sh[f] = src_s.get(f)
                sh['trans'] = TRANS[k]; continue
            if key: memo.setdefault(key, sh['id'])
            beat = pick_beat(beatsT, used, s, order[k], text, i)
            if beat: sh.update(name=beat.get('name'), env=beat.get('env'), expr=beat.get('expr', 'as written'), pose=beat.get('pose', 'as written'), act=beat['act'], cam=beat.get('cam'), source='directed'); who = beat.get('cast')
            else:
                who = None; h = [q for q in L.lexicon_hits(text)] if text else []
                h = [q for q in h if q['name'] not in used and not (beatsT and q['env'] not in worlds)]
                h.sort(key=lambda q: (q['env'] not in worlds, rnd(song['primary'] + q['name'], 99)))
                if h: q = h[0]; used.add(q['name']); sh.update(env=q['env'], expr=q['expr'], pose=q['pose'], act=q['act'], source='lyric: ' + q['name'])
                else:
                    pool = FALL[k]; first = [q for q in shots[:-1] if q['kind'] == k and q.get('source') == 'section' and not q['reuse']]
                    if len(first) >= len(pool):                       # every idea for this part is used: recut an earlier clip instead of generating a lookalike
                        src_s = first[order[k + '_r'] % len(first)]; order[k + '_r'] += 1; sh['reuse'] = src_s['id']
                        for f in ('name','env','expr','pose','act','cast','cam','light','styles','source'): sh[f] = src_s.get(f)
                        sh['sing'] = False; sh['trans'] = TRANS[k]; memo.pop(key, None); continue
                    j = lastfall.get(k, rnd(song['primary'] + k, len(pool))); lastfall[k] = j + 1; e, p, act = pool[j % len(pool)]
                    sh.update(env=worlds[seen_env % len(worlds)], expr=e, pose=p, act=act, source='section'); seen_env += 1
            own = bool(beat) and not sh['env'] and not sh.get('cam')
            sh['cam'] = None if own else sh.get('cam') or CAMS[k][(rnd(song['primary'], 7) + len(shots)) % len(CAMS[k])]
            sh['light'] = L.ENVS[sh['env']][2] if sh['env'] else None
            need_b = '{B}' in sh['act']; sh['cast'] = who if who is not None else ([L.LEAD] + ([B2] if need_b and B2 else []))
            if need_b and not B2: sh['act'] = sh['act'].replace('{B}', 'his own glowing reflection')
            soft = k == 'bridge' and not SCREAM.search(s['notes']); nr = len([q for q in shots if not q['reuse']])
            forced = beat.get('style') if beat else None
            if forced: sh['styles'] = [forced if forced != 'main' else style]
            elif k in ('chorus',) : sh['styles'] = ['real', style]
            elif k in ('pre','break','post') or (k == 'bridge' and not soft): sh['styles'] = [style]
            elif soft or k in ('intro','outro'): sh['styles'] = ['real'] if cast[-1] != L.PARTNER or k != 'outro' else ['real', style]
            else: sh['styles'] = ['real'] if nr % 2 else [style]
            if beat and beat.get('name') and sh['styles'] == [L.ACTION] and (k in ('chorus','break','bridge') or beat['name'] in L.TWIN_FIRST): sh['styles'] = ['real', L.ACTION]
            if set(sh['cast']) and all(L.CHARACTERS[c]['drawn_only'] for c in sh['cast']): sh['styles'] = [style]
            sh['sing'] = bool(text) and L.LEAD in sh['cast'] and k in ('verse','chorus','bridge','pre') and (k == 'chorus' or i % 2 == 0) and not (beat and beat.get('nosing'))
            sh['trans'] = TRANS[k]
    def dress(q, b):
        q.update(name=b.get('name'), env=b.get('env'), expr=b.get('expr', 'as written'), pose=b.get('pose', 'as written'), act=b['act'], source='directed')
        if b.get('cam') or not b.get('env'): q['cam'] = b.get('cam')
        q['light'] = L.ENVS[q['env']][2] if q['env'] else None; nb = '{B}' in b['act']; q['cast'] = b['cast'] if b.get('cast') is not None else ([L.LEAD] + ([B2] if nb and B2 else []))
        if b.get('style'): q['styles'] = [style if b['style'] == 'main' else b['style']]
        if b.get('name') in L.TWIN_FIRST: q['styles'] = ['real', L.ACTION]
        if q['cast'] and all(L.CHARACTERS[c]['drawn_only'] for c in q['cast']): q['styles'] = [style]
        if b.get('nosing') or L.LEAD not in q['cast']: q['sing'] = False
    place_rest(beatsT, used, S, shots, dress)
    if not L.P['realistic'] or not (L.P['require_refs'] or L.CHARACTERS[L.LEAD]['refs'].get('real')):      # realistic shots need a photo
        for q in shots: q['styles'] = list(dict.fromkeys(style if x == 'real' else x for x in q['styles']))
    keep_started(shots, keep or [])
    ks = {}
    for q in shots:                                              # permanent id: follows the scene, not its number, so new timing never moves approved work
        if q['reuse']: continue
        k = hashlib.sha1((q['act'] + str(q['env'])).encode()).hexdigest()[:5]
        while k in ks.values(): k = hashlib.sha1((k + 'x').encode()).hexdigest()[:5]
        q['key'] = ks[q['id']] = k
    for q in shots:
        if q['reuse']: q['key'] = ks[q['reuse']]
    for q in shots: q['cam'] = q['cam'] and L.pronouns(q['cam'], L.CHARACTERS[L.LEAD]['pronoun'])
    heroes(shots)
    return dict(style=style, style_why=why, cast=cast, worlds=worlds, bpm=bpm, bpm_source=bsrc, timing=src, sections=[{f: s[f] for f in ('kind','label','t0','t1')} for s in S], shots=shots, concept=treat.get('concept') or concept(song, hits, style, worlds, cast), arc=arc(S), directed=bool(treat.get('beats')))

def pick_beat(B, used, s, nth, text, i):
    for j, b in enumerate(B):
        if ('b', j) in used: continue
        on = b['on']
        if fits(b, s, nth, text): used.add(('b', j)); return b

def fits(b, s, nth, text):
    on = b['on']
    if on.startswith('@'): return on[1:].split(':')[0] == s['kind'] and int((on.split(':') + ['1'])[1] or 1) == nth
    return norm(on) in norm(text)

def place_rest(B, used, S, shots, dress):
    """A directed scene whose moment was already taken goes to the closest shot that only had a generic idea."""
    lines = [l for s in S for l in s['lines']]
    for j, b in enumerate(B):
        if ('b', j) in used: continue
        on = b['on']; t = next((l['t0'] for l in lines if norm(on) in norm(l['text'])), None) if not on.startswith('@') else next((s['t0'] for s in S if s['kind'] == on[1:].split(':')[0]), None)
        if t is None: t = shots[-1]['end'] if 'outro' in on else shots[-1]['end'] * .6      # the song has no such part: closing scenes go last, others mid-song
        reused = {q['reuse'] for q in shots if q['reuse']}
        c = [q for q in shots if (q['reuse'] or (q['source'] != 'directed' and q['id'] not in reused)) and abs(q['start'] - t) < 60]
        if not c: continue
        q = min(c, key=lambda q: abs(q['start'] - t)); used.add(('b', j)); q['reuse'] = None; dress(q, b)

def keep_started(shots, old):
    """Shots with work already done stay in the video. New timing may move them, never drop them."""
    F = ('name','env','expr','pose','act','cast','cam','light','sing','styles','source'); acts = {(q['act'], q['env']) for q in shots}; mine = {(q['act'], q['env']) for q in old}; used = {q['reuse'] for q in shots if q['reuse']}
    for o in old:
        if (o['act'], o['env']) in acts: continue
        free = [q for q in shots if (q['act'], q['env']) not in mine and (q['reuse'] or q['id'] not in used)] or [q for q in shots if (q['act'], q['env']) not in mine]
        if not free: return
        q = min(free, key=lambda q: abs(q['start'] - o['start']) + (0 if q['kind'] == o['kind'] else 12)); q['reuse'] = None
        for f in F: q[f] = o.get(f)
        for r in shots:                                                        # anything that recut this shot now follows it
            if r['reuse'] == q['id']:
                for f in F: r[f] = q[f]
        acts.add((q['act'], q['env']))
    for q in shots:                                                            # same styles as the work already made
        for o in old:
            if (q['act'], q['env']) == (o['act'], o['env']): q['styles'] = o['styles']

def heroes(shots):
    """Tier A is the smallest set that already makes a good short cut: directed or lyric-driven shots spread over the song."""
    u = [s for s in shots if not s['reuse']]; rank = {'chorus':0,'break':1,'pre':2,'bridge':2,'verse':3,'intro':3,'outro':3,'post':5}
    pick = sorted(u, key=lambda s: (-1 if s.get('name') in L.TWIN_FIRST else rank[s['kind']] + (0 if s['source'] != 'section' else 2), s['start']))[:14 if any(s.get('name') for s in u) else 12]
    for s in shots: s['tier'] = 'A' if s in pick else 'B'

def concept(song, hits, style, worlds, cast):
    names = [L.ENVS[w][0].lower() for w in worlds[:3]]; other = L.CHARACTERS[cast[1]]['name'] if len(cast) > 1 else None
    return f"{L.STYLES[style][0]} and real life trade places across {', '.join(names[:-1])} and {names[-1]}." + (f" The story runs between {L.CHARACTERS[L.LEAD]['name']} and {other}." if other else f" {L.CHARACTERS[L.LEAD]['name']} carries it alone.")

def arc(S):
    m = {'intro':'curious','verse':'close and personal','pre':'pressure building','chorus':'release','post':'shared shout','break':'physical, no thinking','bridge':'the honest part','outro':'letting go'}
    o = []
    for s in S:
        w = m[s['kind']]
        if not o or o[-1] != w: o.append(w)
    return ' → '.join(o)

def highlights(sb, D):
    """Three vertical cuts, 15 to 30 seconds, starting on section edges."""
    out = []; S = sb['sections']
    def add(name, a, why):
        a = max(0, a); b = min(D, a + 24)
        if b - a >= 12 and all(abs(a - o['start']) > 15 for o in out): out.append(dict(name=name, start=round(a, 2), end=round(b, 2), why=why))
    c = [s for s in S if s['kind'] == 'chorus']; br = [s for s in S if s['kind'] in ('break','bridge')]
    if c: add('Hook', c[0]['t0'] - 4, 'last line of the build, then the first chorus')
    if br: add('Payoff', br[-1]['t1'] - 8, 'end of the bridge into the biggest chorus')
    b = [s for s in S if s['kind'] == 'break']
    if b: add('Dance break', b[0]['t0'], 'pure footwork, works without context')
    v = [s for s in S if s['kind'] == 'verse']
    if v: add('Story', v[0]['t0'], 'opening verse sets the joke or the stakes')
    if not out: add('Best 24 seconds', D * .3, 'middle of the song')
    return out[:3]
