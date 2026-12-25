"""Turns a storyboard shot into numbered references plus Seedream (picture) and Seedance 2.5 (video) prompts."""
import re
from . import library as L

def settings(kind): m = L.MODELS[kind]; return dict(m, unlimited=m['require_free'], expected_cost=0 if m['require_free'] else None)

def check_settings(kind, s):
    """Problems that would cost credits or lower quality. An empty list means safe to submit."""
    w = L.MODELS[kind]; bad = []; m = str(s.get('model', '')).lower()
    if m != w['model'].lower(): bad.append(f"BLOCKED: model is {s.get('model') or 'not set'}, your setting is {w['model']}. Do not swap in another model.")
    if w['require_free']:
        if not s.get('unlimited'): bad.append('COSTS CREDITS: Unlimited is off.')
        if s.get('cost') not in (0, '0', 0.0): bad.append(f"COSTS CREDITS: the page shows {s.get('cost') if s.get('cost') is not None else 'no price'}, it must show 0.")
    if kind == 'clip' and str(s.get('resolution', w['resolution'])).upper() != w['resolution'].upper(): bad.append(('COSTS CREDITS' if w['require_free'] else 'BLOCKED') + f": resolution must be {w['resolution']}.")
    if kind == 'clip' and not 4 <= int(s.get('seconds', 0)) <= 30: bad.append('BLOCKED: length must be 4 to 30 seconds.')
    return bad

def tidy(t, refs):
    n = next((i + 1 for i, r in enumerate(refs) if r['role'].startswith('art style')), None)
    t = t.replace('the art style of the style picture', f'the art style of image {n}') if n else t.replace(' in exactly the art style of the style picture', '')
    return re.sub(r'\s+', ' ', re.sub(r'\.(\s*\.)+', '.', t)).strip()

def desc(cast, style):
    return {c: L.CHARACTERS[c]['real' if style == 'real' else 'drawn'] for c in cast}

def fill(act, cast, style, first=True):
    lead = L.CHARACTERS[L.LEAD]; act = L.pronouns(act, lead['pronoun']); a = lead['noun']; o = L.others(cast)
    bn = L.CHARACTERS[o[0]]['noun'] if o else L.pronouns('his own glowing reflection', lead['pronoun'])
    return act.replace("{A}'s", a + "'s").replace('{A}', a).replace("{B}'s", bn + "'s").replace('{B}', bn)

def cap(s): return s[:1].upper() + s[1:]

def refs_for(sh, style):
    r = []; must = L.P['require_refs']
    def add(path, role):
        if path and all(x['path'] != path for x in r): r.append({'path': path, 'role': role})
    sp, sr = L.P['style_refs'].get(style) or (f'{L.PACK}/STYLE {style}.png', 'art style')
    if style == L.ACTION and (must or L.exists(sp)): add(sp, sr)
    for c in sh['cast']:
        ch = L.CHARACTERS[c]; F = (ch['refs'].get('real') if style == 'real' and not ch['drawn_only'] else ch['refs'].get('drawn') or (None if must else ch['refs'].get('real'))) or []
        if not F and (must or c == L.LEAD): add(f"{L.PACK}/NEEDED {ch['name']} {'photo' if style == 'real' and not ch['drawn_only'] else 'sheet'}.png", f"{ch['name']} picture (missing)")
        for p, label in F: add(p, f"{ch['name']} {label}")
    if style not in ('real', L.ACTION) and (must or L.exists(sp)): add(sp, sr)
    if sh['env']:
        e = env_path(sh['env'], style)
        if must or L.exists(e): add(e, 'location')
    return r[:9]

def env_path(env, style):
    have = L.ENV_ASSETS.get(env, {}).get(style)
    return have or f"{L.PACK}/ENV {env} {style}.png"

def who(sh, style, refs):
    out = []
    for c in sh['cast']:
        n = [str(i + 1) for i, r in enumerate(refs) if r['role'].startswith(L.CHARACTERS[c]['name']) or (c == L.LEAD and r['role'].startswith('art style and outfit'))]
        out.append(cap(L.CHARACTERS[c]['real' if style == 'real' else 'drawn']) + (f" (image {' and '.join(n)})" if n else '') + '.')
    return ' '.join(out)

def look(sh, style, twin_of=None):
    """Still frame. twin_of = filename of the approved realistic frame to redraw with the same composition."""
    refs = refs_for(sh, style); S = L.STYLES[style]
    if twin_of: refs = [{'path': twin_of, 'role': 'approved frame to redraw'}] + refs
    st = next((i + 1 for i, r in enumerate(refs) if r['role'].startswith('art style')), None); ev = next((i + 1 for i, r in enumerate(refs) if r['role'] == 'location'), None)
    people = who(sh, style, refs); act = cap(fill(sh['act'], sh['cast'], style))
    p = [S[1]]
    if twin_of: p.append(f"Redraw image 1 as this kind of frame with the identical composition, camera angle, poses and lighting direction.")
    else: p.append('One single cinematic wide frame, not a character sheet.')
    if people: p.append(people)
    if sh['env']: p.append(f"Location: {L.ENVS[sh['env']][1]}" + (f' as in image {ev}.' if ev else '.'))
    p.append('The exact moment just before the action peaks: ' + act.rstrip('.') + '.')
    if sh['cast'] and sh['expr'] != 'as written': p.append(L.pronouns(f"His expression: {sh['expr']}. Pose: {sh['pose']}.", L.CHARACTERS[L.LEAD]['pronoun']))
    if sh['cam']: p.append(f"Camera: {sh['cam']}, frozen on its first frame.")
    if sh['light']: p.append(f"Light: {sh['light']}.")
    if st: p.append(f'Match the art style of image {st} exactly.')
    p.append('Correct anatomy, five fingers on each hand, clean readable silhouette.' + always(sh) + ' No text, no logos, no extra people.')
    return tidy(' '.join(p), refs), refs, f"{S[2]}, {L.NEGATIVE}"

def always(sh): return ''.join(' ' + L.CHARACTERS[c]['always'] for c in sh['cast'] if L.CHARACTERS[c]['always'])

def clip(sh, style, look_file, audio=None):
    """Seedance 2.5: opening frame, then motion, camera, performance, constraints."""
    refs = [{'path': look_file, 'role': 'approved opening frame'}] + [r for r in refs_for(sh, style) if r['role'] not in ('location',)][:5]
    S = L.STYLES[style]; act = cap(fill(sh['act'], sh['cast'], style)); d = seconds(sh); noun = L.CHARACTERS[L.LEAD]['noun']
    p = [f'Open exactly on image 1 and keep its characters, faces, outfits, location and art style unchanged for the whole shot. {S[1]}', f'Action: {act.rstrip(".")}.', (f"Camera: {sh['cam']}. " if sh['cam'] else '') + f"One continuous {d}-second shot, no cuts."]
    if sh['sing'] and audio:
        words = sh['lyric'].replace(' / ', ', '); refs.append({'path': audio, 'role': 'vocal for lip sync'})
        p.append(f'{cap(noun)} performs to camera, singing the exact words of audio 1 with precise lip sync: "{words}". ' + ('Anyone else keeps their mouth closed.' if len(sh['cast']) > 1 else ''))
    elif sh['cast']: p.append('Nobody is singing or talking.')
    p.append(f"Motion: natural weight and follow-through in hair and clothing, {'snappy key poses with impact frames on the hits' if style != 'real' else 'realistic physics, believable muscle and fabric movement'}. " + (f"Light: {sh['light']}. " if sh['light'] else '') + "Faces, hands and proportions stay stable, no morphing.")
    p.append((always(sh).strip() + ' ').lstrip() + 'No text, no subtitles, no logos.')
    return tidy(' '.join(p), refs), refs, f"{S[2]}, {L.NEGATIVE}, morphing, flicker, sudden cuts"

def seconds(sh):
    import math
    return int(min(10, max(4, math.ceil(sh['end'] - sh['start'] + .4))))
