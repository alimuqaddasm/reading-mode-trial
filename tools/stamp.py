#!/usr/bin/env python3
"""Write the list of page files, each with its fingerprint, and a version made from them into sw.js. Run after any change
to a page file, else installed programs keep the old one. tools/, .github/, README.md and dot files are not page files."""
import hashlib, json, pathlib, re


def stamp(D):
    D = pathlib.Path(D); names = []
    for p in D.rglob('*'):
        r = p.relative_to(D)
        if p.is_file() and r.parts[0] != 'tools' and not any(x.startswith('.') or x == '__pycache__' for x in r.parts) and r.as_posix() not in ('sw.js', 'README.md'):
            names.append(r.as_posix())
    files = {f: hashlib.sha256((D / f).read_bytes()).hexdigest()[:16] for f in sorted(names)}
    sw = (D / 'sw.js').read_text(encoding='utf-8')
    rest = re.sub(r"const (VERSION|FILES) = .*;", "", sw)
    v = hashlib.sha256((rest + json.dumps(files)).encode()).hexdigest()[:12]
    sw = re.sub(r"const VERSION = .*;", f"const VERSION = '{v}';", sw)
    sw = re.sub(r"const FILES = .*;", lambda m: "const FILES = " + json.dumps(files) + ";", sw)
    (D / 'sw.js').write_text(sw, encoding='utf-8', newline='\n')
    return v


if __name__ == '__main__':
    print(stamp(pathlib.Path(__file__).resolve().parent.parent))
