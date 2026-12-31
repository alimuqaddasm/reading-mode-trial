#!/usr/bin/env python3
"""Bring what is live on Reading Mode (branch gh-pages of reading-mode) into this offline page, keeping the offline parts.

  python3 tools/join.py <folder with the live page>          join, write, stamp
  python3 tools/join.py <folder with the live page> --look   only say whether something is new

tools/live/ holds the live page as it was at the last join. app.js and index.html are joined three ways (that copy, this
page, the live page now); every other file the live page names is a plain copy. Nothing is written when a change cannot be
joined safely: the reason is printed and the exit code is 3."""
import hashlib, pathlib, re, subprocess, sys, tempfile
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from stamp import stamp

D = pathlib.Path(__file__).resolve().parent.parent
BASE = D / 'tools/live'
HERE = {'kit/badge.js': 'badge.js'}  # files that have another place in this page
JOINED = ('app.js', 'index.html')
rd = lambda p: p.read_bytes().replace(b'\r\n', b'\n')


def refs(html):
    out = re.findall(r'<(?:script|link|img)\b[^>]*?\b(?:src|href)="([^"]+)"', html.decode())
    return [u.split('?')[0].removeprefix('./') for u in out if not re.match(r'[a-z]+:|//|#', u)]


def live_files(L):
    return sorted({'index.html', *refs(rd(L / 'index.html'))})


def fingerprint(L):
    h = hashlib.sha256()
    for f in live_files(L): h.update(f.encode() + b'\0' + (rd(L / f) if (L / f).is_file() else b'missing') + b'\0')
    for f in ('join.py', 'stamp.py', 'test.py'): h.update(rd(D / 'tools' / f))  # a better tool earns a new try
    return h.hexdigest()[:12]


def stop(why):
    print(why); sys.exit(3)


def merge(name, L):
    with tempfile.TemporaryDirectory() as t:
        ps = []
        for n, src in (('offline', D / name), ('before', BASE / name), ('live', L / name)):
            p = pathlib.Path(t, n); p.write_bytes(rd(src)); ps.append(str(p))
        m = subprocess.run(['git', 'merge-file', '-p', *ps], capture_output=True)
    if m.returncode:
        spots = re.findall(rb'^>>>>>>> ', m.stdout, re.M)
        stop(f'{name}: {len(spots) or "some"} place(s) were changed on the live page where the offline page has its own version. They must be joined by hand.')
    return m.stdout


def main():
    L = pathlib.Path(sys.argv[1]).resolve(); names = live_files(L)
    for f in names:
        if not (L / f).is_file() or not (L / f).resolve().is_relative_to(L): stop(f'The live page names a file that is not there: {f}')
    new = [f for f in names if not (BASE / f).is_file() or rd(BASE / f) != rd(L / f)]
    if '--look' in sys.argv:
        print('new' if new else 'same', fingerprint(L)); return
    if not new: print('Nothing new.'); return
    out = {}
    for f in JOINED:
        if f in new: out[f] = merge(f, L)
    html, app = out.get('index.html', rd(D / 'index.html')), out.get('app.js', rd(D / 'app.js'))
    # things that would join without a clash and still be wrong with no internet
    google = lambda b: sorted(re.findall(rb'https://fonts\.googleapis\.com/[^"\')]+', b))
    if google(rd(L / 'index.html')) != google(rd(BASE / 'index.html')) or google(rd(L / 'style.css')): stop('The live page asks for other fonts. They must be added to fonts/ and fonts.css here.')
    old = set(rd(D / 'app.js').splitlines())
    odd = [l for l in app.splitlines() if l not in old and re.search(rb'\bDATA\b|\bghBlob\(|\bnotesSha\b|\bflush\(|\bGONE\b|\bdirty\b|hub-data/|hub-notes/', l)]
    if odd: stop('The live page reads or saves lesson files or notes in a new way, which would not work offline by itself: ' + odd[0].decode(errors='replace').strip()[:200])
    for f in names:
        if f in JOINED: continue
        to = HERE.get(f, f)
        if to not in refs(html): stop(f'{f} is on the live page but not in the offline page.')
        if f in new:
            if f.endswith('.css') and re.search(rb'@import|url\((?!["\']?data:)', rd(L / f)): stop(f'{f} now loads other files. They must be added here by hand.')
            out[to] = rd(L / f)
    for f, b in out.items(): (D / f).parent.mkdir(parents=True, exist_ok=True); (D / f).write_bytes(b)
    for f in new: (BASE / f).parent.mkdir(parents=True, exist_ok=True); (BASE / f).write_bytes(rd(L / f))
    print('Joined ' + ', '.join(new) + '. Page version ' + stamp(D))


if __name__ == '__main__':
    main()
