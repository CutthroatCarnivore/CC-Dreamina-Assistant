"""Writes a VideoForge job. Format: docs/INTEGRATIONS.md. VideoForge makes the instant lyric, visualizer and loop videos; this tool makes the generated-clip film."""
import json, struct, pathlib
from . import library as L, story
STYLE = {'real': 0, 'anime': 1, 'citypop': 2, 'riso': 3, 'comic': 4, 'cartoon': 5}

def write(out, title, audio, lyrics, style, cast=(), height=1080):
    n = [L.CHARACTERS[c].get('videoforge') for c in cast]; n = [x for x in n if isinstance(x, int) and 0 <= x <= 11]
    cfg = json.dumps(dict(title=title[:120], style=1 if style == L.ACTION else STYLE.get(style, 1), artist=n[0] if n else 0, guest=n[1] if len(n) > 1 else -1, height=height, lyrics=lyrics or ''), ensure_ascii=False).encode()
    if len(cfg) > 2_000_000: raise ValueError('Lyrics are too long for VideoForge')
    out = pathlib.Path(out); out.parent.mkdir(parents=True, exist_ok=True); t = out.with_suffix('.part'); t.write_bytes(b'CCV7' + struct.pack('<I', len(cfg)) + cfg + pathlib.Path(audio).read_bytes()); t.replace(out); return str(out)

def read(path):
    """Checks a job the same way VideoForge does."""
    b = pathlib.Path(path).read_bytes(); n = struct.unpack('<I', b[4:8])[0]
    if b[:4] != b'CCV7' or n > 2_000_000 or n + 8 >= len(b): raise ValueError('Not a VideoForge job')
    c = json.loads(b[8:8 + n])
    for k, lo, hi in (('style', 0, 5), ('artist', 0, 11), ('guest', -1, 11)):
        if not isinstance(c[k], int) or not lo <= c[k] <= hi: raise ValueError(k)
    return c, b[8 + n:]
