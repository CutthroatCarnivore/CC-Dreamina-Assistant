"""Finds finished downloads, works out which shot each belongs to, copies it to the library and checks it. Originals are never moved or deleted."""
import sys, pathlib, shutil, time, json, os, re
from . import media, config
EXT = {'.png', '.jpg', '.jpeg', '.webp', '.mp4', '.mov', '.webm'}; VID = {'.mp4', '.mov', '.webm'}

def busy():
    """True while OBS is running, so checks and renders stay on one low-priority worker."""
    try:
        if sys.platform == 'win32': return b'obs64.exe' in media.run(['tasklist', '/FI', 'IMAGENAME eq obs64.exe']).stdout.lower()
        return bool(media.run(['pgrep', '-ix', 'obs']).stdout.strip())
    except OSError: return False

def settled(p):
    a = p.stat()
    if time.time() - a.st_mtime < 3 or a.st_size == 0: return False
    return not any(p.with_name(p.name + x).exists() for x in ('.crdownload', '.part', '.download'))

class Watcher:
    def __init__(s, cfg, st): s.c, s.st, s.seen, s.last = cfg, st, {}, {}
    def match(s, p, ph):
        kind = 'clip' if p.suffix.lower() in VID else 'look'
        for r in s.st.rows('select id from items where kind=? and live=1 and instr(?, id)>0 order by length(id) desc limit 1', kind, p.stem): return r['id'], 'file name'
        sub = s.st.rows("select id,data,needs from items where kind=? and status='submitted' and live=1 order by updated", kind)
        if kind == 'clip' and ph:
            c = []
            for r in s.st.rows("select id,needs from items where kind='clip' and live=1 and status in ('submitted','ready','redo','review')"):
                f = s.st.one("select phash from takes where item=? and state='approved'", (json.loads(r['needs']) or [''])[0])
                if f and f['phash']: c.append((media.dist(ph, f['phash']), r['id']))
            c.sort()
            if c and c[0][0] <= 46 and (len(c) == 1 or c[1][0] - c[0][0] >= 12): return c[0][1], 'first frame matches the approved picture'
        if len(sub) == 1: return sub[0]['id'], 'only shot waiting'
        if not sub:                                             # one click gives several pictures: the rest belong to the shot that just got its first
            last = s.st.one("select i.id, count(t.id) n, max(t.id) m from items i join takes t on t.item=i.id where i.kind=? and i.status='review' and i.live=1 group by i.id order by m desc limit 1", kind)
            if last and last['n'] < 6 and time.time() - s.last.get(last['id'], 0) < 900: return last['id'], 'came with the last one'
        return None, 'unknown'
    def scan(s, folders=None, only_new=None):
        got = []
        for d in folders or s.c['downloads']:
            d = pathlib.Path(d)
            if not d.is_dir(): continue
            for p in sorted(d.iterdir()):
                if p.suffix.lower() not in EXT or p.name.startswith('.') or not p.is_file(): continue
                k = (str(p), p.stat().st_mtime, p.stat().st_size)
                if k in s.seen or (only_new and p.stat().st_mtime < only_new) or not settled(p): continue
                r = s.take(p); s.seen[k] = 1
                if r: got.append(r)
        return got
    def take(s, p, item=None, force=False):
        p = pathlib.Path(p); h = media.sha(p); dup = s.st.one('select id,item from takes where sha=?', h)
        if dup and not (item and dup['item'] != item): return dict(file=p.name, item=dup['item'], result='already in the library')
        ph = media.dhash(s.c, p); how = 'you chose it'
        if not item: item, how = s.match(p, ph)
        if not item:
            if not re.search(r'dreamina|jimeng|seed(ream|ance)|capcut', p.name, re.I): return None          # some other download, not ours
            dst = pathlib.Path(s.c['media']) / '_unsorted' / p.name; s.copy(p, dst, h); s.st.add_take(None, dst, h, ph, None, dict(problems=['Could not tell which shot this is'])); return dict(file=p.name, item=None, result='needs sorting', path=str(dst))
        it = s.st.one('select * from items where id=?', item); data = json.loads(it['data']); n = len(s.st.rows('select id from takes where item=?', item)) + 1
        ext = p.suffix.lower(); dst = pathlib.Path(s.c['media']) / it['song'][:8] / ('pictures' if it['kind'] == 'look' else 'clips') / f'{item}_take{n}{ext}'
        s.last[item] = time.time(); s.copy(p, dst, h); start = s.st.approved((json.loads(it['needs']) or [''])[0]) if it['kind'] == 'clip' else None
        sc, rep = media.score(s.c, dst, data, start); near = [t for t in s.st.rows('select item,phash from takes where item=? and phash is not null', item) if media.dist(t['phash'], ph) <= 6]
        if near and it['kind'] == 'look': rep['problems'].append('Nearly the same picture as an earlier take'); sc = max(0, sc - 5)
        rep['matched_by'] = how; s.st.add_take(item, dst, h, ph, sc, rep)
        if dup: 
            with s.st.db() as d: d.execute('delete from takes where id=? and item is null', (dup['id'],))
        return dict(file=p.name, item=item, result='saved', score=sc, problems=rep['problems'], matched_by=how, path=str(dst))
    def copy(s, a, b, h):
        b.parent.mkdir(parents=True, exist_ok=True); tmp = b.with_name('.' + b.name + '.part'); shutil.copy2(a, tmp)
        if media.sha(tmp) != h: tmp.unlink(); raise IOError(f'Copy of {a} did not verify')
        os.replace(tmp, b)
