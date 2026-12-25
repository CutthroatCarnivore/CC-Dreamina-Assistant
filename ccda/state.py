"""One SQLite file holds the whole production. Safe to stop at any moment and to rebuild plans underneath."""
import sqlite3, json, pathlib, datetime, contextlib
SCHEMA = """
create table if not exists items(id text primary key, song text, title text, rank integer, ord integer, shot text, tier text, kind text, style text, output text, needs text, data text, plan_hash text, status text default 'ready', note text default '', live integer default 1, updated text);
create table if not exists takes(id integer primary key, item text, path text unique, sha text, phash text, score real, report text, state text default 'review', added text);
create table if not exists log(at text, item text, what text);
create index if not exists i1 on items(song, ord); create index if not exists t1 on takes(item);
"""
STATUSES = ('ready', 'submitted', 'review', 'approved', 'redo', 'blocked')
now = lambda: datetime.datetime.now().strftime('%m/%d/%Y %I:%M:%S %p')

class State:
    def __init__(s, path):
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True); s.path = str(path)
        with s.db() as d: d.executescript('pragma journal_mode=wal;' + SCHEMA)
    @contextlib.contextmanager
    def db(s):
        d = sqlite3.connect(s.path, timeout=30); d.row_factory = sqlite3.Row
        try:
            with d: yield d
        finally: d.close()
    def rows(s, q, *a):
        with s.db() as d: return [dict(r) for r in d.execute(q, a)]
    def one(s, q, *a): r = s.rows(q, *a); return r[0] if r else None
    def sync(s, planning):
        """Load the newest plans. Work already submitted, approved or marked is never touched."""
        import hashlib; new = changed = 0; seen = []
        q = pathlib.Path(planning) / 'DREAMINA_QUEUE.jsonl'
        with s.db() as d:
            old = {r['id']: (r['plan_hash'], r['status']) for r in d.execute('select id,plan_hash,status from items')}
            for n, l in enumerate(q.read_text(encoding='utf-8').splitlines(True) if q.exists() else []):
                i = json.loads(l); h = hashlib.sha1((i['prompt'] + json.dumps(i['refs'])).encode()).hexdigest(); seen.append(i['id'])
                if i['id'] not in old:
                    new += 1; d.execute('insert into items(id,song,title,rank,ord,shot,tier,kind,style,output,needs,data,plan_hash,updated) values(?,?,?,?,?,?,?,?,?,?,?,?,?,?)', (i['id'], i['song'], i['title'], i['rank'], n, i['shot'], i['tier'], i['kind'], i['style'], i['output'], json.dumps(i['needs']), l, h, now()))
                else:
                    ph, st = old[i['id']]
                    if ph != h and st in ('ready', 'redo'): changed += 1; d.execute('update items set data=?,plan_hash=?,updated=? where id=?', (l, h, now(), i['id']))
                    d.execute('update items set rank=?,ord=?,live=1 where id=?', (i['rank'], n, i['id']))
            gone = set(old) - set(seen); d.executemany('update items set live=0 where id=?', [(g,) for g in gone])
        return dict(new=new, changed=changed, retired=len(gone), total=len(seen))
    def set(s, item, status, note=None):
        assert status in STATUSES, status
        with s.db() as d:
            d.execute('update items set status=?, note=coalesce(?,note), updated=? where id=?', (status, note, now(), item)); d.execute('insert into log values(?,?,?)', (now(), item, status + (': ' + note if note else '')))
    def add_take(s, item, path, sha, ph, score, report):
        with s.db() as d:
            d.execute('insert or ignore into takes(item,path,sha,phash,score,report,added) values(?,?,?,?,?,?,?)', (item, str(path), sha, ph, score, json.dumps(report), now()))
            if item: d.execute("update items set status='review', updated=? where id=? and status not in ('approved')", (now(), item))
            d.execute('insert into log values(?,?,?)', (now(), item, f'file added, quality {score}'))
    def approve(s, take):
        t = s.one('select * from takes where id=?', take)
        with s.db() as d:
            d.execute("update takes set state='review' where item=? and state='approved'", (t['item'],)); d.execute("update takes set state='approved' where id=?", (take,)); d.execute("update items set status='approved', updated=? where id=?", (now(), t['item'])); d.execute('insert into log values(?,?,?)', (now(), t['item'], f"approved {t['path']}"))
        return t
    def approved(s, item): r = s.one("select path from takes where item=? and state='approved'", item); return r and r['path']
    def next_up(s, n=1, song=None, kind=None):
        """The next things worth clicking: priority song first, Tier A first, only when what they need is approved."""
        done = {r['id'] for r in s.rows("select id from items where status='approved'")}; out = []
        for r in s.rows("select * from items where live=1 and status in ('redo','ready') and (? is null or song=?) and (? is null or kind=?) order by rank, tier, status='ready', ord", song, song, kind, kind):
            if all(x in done for x in json.loads(r['needs'])): out.append(r)
            if len(out) >= n: break
        return out
