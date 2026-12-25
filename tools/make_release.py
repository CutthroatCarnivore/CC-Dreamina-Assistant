"""Builds the release zip. Sets the launcher permissions that a browser upload to GitHub loses."""
import pathlib, sys, zipfile, hashlib
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from ccda import __version__ as V
KEEP = ['ccda', 'docs', 'assets', 'tests', 'README.md', 'LICENSE', 'CHANGELOG.md', 'Start.command', 'Start.bat', 'start.sh']; name = f'CC-Dreamina-Assistant-{V}'; out = R / 'dist' / f'{name}.zip'; out.parent.mkdir(exist_ok=True)
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for k in KEEP:
        for p in sorted([R / k] if (R / k).is_file() else (R / k).rglob('*')):
            if not p.is_file() or '__pycache__' in p.parts or p.name == '.DS_Store': continue
            b = p.read_bytes(); x = p.suffix in ('.sh', '.command')
            if x: b = b.replace(b'\r\n', b'\n')
            if p.suffix == '.bat': b = b.replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')
            i = zipfile.ZipInfo(f'{name}/{p.relative_to(R).as_posix()}', (2026, 1, 1, 0, 0, 0)); i.create_system = 3; i.external_attr = (0o100755 if x else 0o100644) << 16; i.compress_type = zipfile.ZIP_DEFLATED; z.writestr(i, b)
h = hashlib.sha256(out.read_bytes()).hexdigest(); (out.parent / f'{name}.zip.sha256').write_text(f'{h}  {name}.zip\n'); print(out, h)
