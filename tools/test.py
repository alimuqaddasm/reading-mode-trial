#!/usr/bin/env python3
"""Checks this offline page in Edge against a stand-in GitHub with made-up lessons (no real lesson, note or key is used).
  python3 tools/test.py <folder with the live page> [groups]      about 80 seconds
V: every kind of page looks the same as on the live page, with and without internet.  A: download, restart with no
internet, fonts, audio, a comment typed offline.  B: new material arrives by itself.  C: typing is never interrupted, two
devices.  D: a new version of the page itself.  E: a new course."""
import asyncio, base64, functools, hashlib, http.server, json, pathlib, re, shutil, sys, tempfile, threading, time
from playwright.async_api import async_playwright
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from stamp import stamp
sys.stdout.reconfigure(encoding='utf-8')
SRC = pathlib.Path(__file__).resolve().parent.parent
LIVE = pathlib.Path(sys.argv[1]).resolve()
GROUPS = sys.argv[2] if len(sys.argv) > 2 else 'VABCDE'
T = pathlib.Path(tempfile.mkdtemp(prefix='rmtest'))
J = lambda v: json.dumps(v, ensure_ascii=False).encode()
sha = lambda b: hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest()

# ---------- made-up lessons, one of every kind of block ----------
UR = 'یہ آزمائشی سطر ہے، اس میں کوئی اصل سبق نہیں'
def s(t, sch=(), c=False): return {'sch': list(sch), 'refs': 'U1.1/P001:1', 'h': t, 'c': c}
def items(tag):
    o = [{'t': 'intro', 'id': 'i1', 'sch': ['S'], 's': [s(UR), s(UR, 'S')]}, {'t': 'para', 'id': 'b1', 'sch': [], 's': [s(f'{UR} {tag}', c=True), s(UR)], 'tc': None},
         {'t': 'tnote', 'id': 'b2', 'sch': [], 'h': 'Editor note, made up. ' + UR, 'refs': '', 'tc': 1}, {'t': 'h2', 'id': 'h1', 'h': '۱۔ پہلا حصہ'}, {'t': 'para', 'id': 'b3', 'sch': [], 's': [s(UR), s('<b>نمایاں</b> ' + UR)], 'tc': None},
         {'t': 'h3', 'id': 'h2', 'h': 'ذیلی عنوان', 'kinds': ['kind'], 'lines': '1-4'}, {'t': 'hadith', 'id': 'b4', 'sch': ['S'], 'refs': 'x', 'tc': None, 'ref': 'کتاب، ص 1', 'ar': ['متن تجريبي للاختبار'], 'said': [UR], 'matn': ['متن تجريبي طويل للاختبار']},
         {'t': 'tr', 'id': 'b5', 'sch': [], 's': [s(UR)], 'tc': None}, {'t': 'ayah', 'id': 'b6', 'sch': [], 'refs': '', 'tc': None, 'ref': 'آزمائش', 'ar': ['نص تجريبي']}, {'t': 'list', 'id': 'b7', 'sch': [], 's': [s(UR), s(UR), s(UR)], 'tc': None},
         {'t': 'q', 'id': 'q1', 'sch': [], 'qid': 'Q1', 'title': 'Made-up question', 'now': 'open', 'context': 'context', 'question': 'why', 'text': 'متن', 'text_source': 'src', 'ruling': 'none', 'rnote': 'note'},
         {'t': 'ikh', 'id': 'k1'}, {'t': 'quote', 'id': 'b8', 'sch': [], 'ar': ['نقل تجريبي'], 'said': [], 'matn': [], 'ref': 'کتاب', 'refs': '', 'unverified': True}, {'t': 'ikh-end', 'id': 'k2'},
         {'t': 'omitted', 'id': 'o1', 'sch': [], 'reason': 'made up', 'lines': [UR, UR], 'refs': ''}]
    for n in range(20, 50): o.append({'t': 'para', 'id': f'b{n}', 'sch': [], 's': [s(f'{UR} {n}'), s(UR + ' ' + UR)], 'tc': 1 if n == 30 else None})
    return o + [{'t': 'khulasa', 'id': 'z1', 'sch': [], 'items': [{'n': '1', 'sch': [], 's': [s(UR)]}]}]
FL = [{'kind': 'Handout', 'name': 'made up.docx', 'path': 'x/made up.docx', 'url': 'https://github.com/x/y/blob/main/x.docx'}]
DOC = {'title': 'Made up', 'repo': 'x', 'path': 'x/doc.md', 'url': 'https://github.com/x/y', 'text': f'# Title\n\n{UR}\n\n- one\n- two\n\n| a | b |\n\n```\ncode\n```\n\nEnglish **bold** `code`.'}
def lesson(n, tag='', **k): return dict({'fasl': 'x', 'label': f'S{n}', 'file_base': f'S{n:02}', 'title': f'سبق {n} {tag}', 'items': items(tag), 'kind': 'sabaq', 'course': 'zm', 'code': f'ZM B1 S{n}', 'bab': 1, 'n': n, 'slug': f'S{n:02}', 'section': '', 'sources': ['U1.1'], 'ref': 'ref', 'L': 1, 'Ls': 'taught', 'md': 'https://github.com/x/y', 'files': FL, 'changes': []}, **k)
def sab(n): return {'n': n, 'slug': f'S{n:02}', 'label': f'S{n}', 'title': f'سبق {n}', 'section': '', 'L': 1, 'Ls': 'taught', 'sources': ['U1.1'], 'text': False, 'notes': 1, 'q': 1, 'tc': 1}
def course(i, ur, code): return {'id': i, 'code': code, 'ur': ur, 'repo': 'x', 'atlas': 'mahdaviyat', 'babs': [{'n': 1, 'sabaq': [sab(8), sab(9), sab(10)], 'lessons': [{'L': 1, 'slug': 'L01', 'variant': 'v1', 'where': 'x', 'title': 'کلاس', 'same_as': ''}]}], 'papers': [{'i': 0, 'path': 'plans/one.md', 'title': UR}]}
MP4 = (SRC / 'tools/tone.mp4').read_bytes()
AMAP = lambda n: J({'src': f'audio/zm/B1/S{n:02}.mp4', 'dur': 8.0, 'seg': [[0.0, 2.0, 'b1'], [2.0, 5.0, 'b3'], [5.0, 8.0, 'b7']], 'from': 'made up'})
FIX = {'reading/index.json': J({'courses': [course('zm', 'ذکرِ منعم', 'ZM')], 'atlases': [{'id': 'mahdaviyat', 'name': 'Mahdaviyat', 'ur': 'مہدویت', 'other': 9, 'babs': [{'n': 1, 'ur': 'باب', 'fasls': [{'id': 'U1.1', 'ur': 'فصل', 'parts': [{'id': 'U1.1', 'label': 'فصل ۱', 'title': 'عنوان'}], 'used': [{'course': 'zm', 'code': 'ZM B1 S9', 'bab': 1, 'n': 9, 'slug': 'S09'}]}, {'id': 'U1.2', 'ur': 'فصل', 'parts': [], 'used': []}]}]}], 'log': ['x'], 'made': '2026-12-31'}),
       **{f'reading/zm/B1/S{n:02}.json': J(lesson(n)) for n in (8, 9, 10)}, 'reading/zm/B1/S09.src.json': J({'U1.1/P001': {'code': 'U1.1', 'role': 'x', 'sch': 'S', 'nukta': 'x', 'point': 'x', 's': {'1': UR}}}),
       'reading/zm/B1/L01.json': J(lesson(1, kind='class', L=1, variant='v1', same_as='', where='x', slug='L01')), 'reading/zm/papers/000.json': J(DOC), 'reading/mahdaviyat/other.json': J(DOC), 'reading/mahdaviyat/B1/atlas.json': J(DOC),
       'reading/mahdaviyat/B1/U1.1.json': J({'id': 'U1.1', 'fasl': 'U1.1', 'label': 'فصل ۱', 'file_base': 'x', 'title': 'عنوان', 'items': items('atlas'), 'kind': 'fasl', 'atlas': 'mahdaviyat', 'bab': 1, 'fasl_id': 'U1.1', 'used': [], 'files': FL}),
       'audio/index.json': J({'zm/B1/S09': 'audio/zm/B1/S09.json', 'zm/B1/S10': 'audio/zm/B1/S10.json'}), 'audio/zm/B1/S09.json': AMAP(9), 'audio/zm/B1/S09.mp4': MP4, 'audio/zm/B1/S10.json': AMAP(10), 'audio/zm/B1/S10.mp4': MP4}
LATER = ('reading/zm/B1/S10.json', 'audio/zm/B1/S10.json', 'audio/zm/B1/S10.mp4')
LS = J({'version': 1, 'made': '2026-12-31T06:01:00Z', 'courses': {}})

class GH:  # the stand-in GitHub
    def __init__(s): s.f = dict(FIX); [s.f.pop(k) for k in LATER]; s.notes = b'{"notes":{},"marks":{}}\n'; s.on = True; s.puts = 0
    def N(s): return json.loads(s.notes)
    async def h(s, route):
        q = route.request
        if not s.on: return await route.abort('internetdisconnected')
        H = {'access-control-allow-origin': '*', 'access-control-allow-headers': '*', 'access-control-allow-methods': '*'}
        if q.method == 'OPTIONS': return await route.fulfill(status=204, headers=H)
        if q.headers.get('authorization') != 'Bearer test-key': return await route.fulfill(status=401, headers=H, body='{}')
        u = q.url.split('?')[0]; raw = 'raw' in q.headers.get('accept', '')
        ok = lambda b, t='application/json': route.fulfill(status=200, headers=H, content_type=t, body=b)
        wrap = lambda b: b if raw else J({'sha': sha(b), 'content': base64.b64encode(b).decode()})
        if u.endswith('/hub-data/commits/main'): return await ok(hashlib.sha1(J({k: sha(v) for k, v in sorted(s.f.items())})).hexdigest(), 'text/plain')
        if '/hub-data/git/trees/' in u: return await ok(J({'truncated': False, 'tree': [{'path': k, 'type': 'blob', 'sha': sha(v), 'size': len(v)} for k, v in s.f.items()]}))
        if '/hub-data/git/blobs/' in u:
            for v in s.f.values():
                if sha(v) == u.split('/')[-1]: return await ok(v, 'application/octet-stream')
        if '/hub-data/contents/' in u and (v := s.f.get(u.split('/contents/')[1])) is not None: return await ok(v)
        if u.endswith('/hub-notes/contents/notes.json'):
            if q.method == 'PUT':
                b = json.loads(q.post_data)
                if b.get('sha') != sha(s.notes): return await route.fulfill(status=409, headers=H, body='{}')
                s.notes = base64.b64decode(b['content']); s.puts += 1; return await ok(J({'content': {'sha': sha(s.notes)}}))
            return await ok(wrap(s.notes))
        if u.endswith('/hub-notes/contents/layers.json'): return await ok(wrap(LS))
        await route.fulfill(status=404, headers=H, body='{}')

class Q(http.server.SimpleHTTPRequestHandler):
    extensions_map = {**http.server.SimpleHTTPRequestHandler.extensions_map, '.webmanifest': 'application/manifest+json', '.js': 'text/javascript', '.woff2': 'font/woff2'}
    def log_message(s, *a): pass
class Web(http.server.ThreadingHTTPServer): request_queue_size = 128  # the page asks for all its files at once
def serve(name, src=SRC):
    d = T / 'www' / name; shutil.copytree(src, d / 'rm', ignore=shutil.ignore_patterns('.git', '.github', '__pycache__', 'plan-*', 'observatory', 'tools'))
    v = Web(('127.0.0.1', 0), functools.partial(Q, directory=str(d))); threading.Thread(target=v.serve_forever, daemon=True).start()
    return v, f'http://localhost:{v.server_port}/rm/', d / 'rm'
res = []
def ck(n, ok, x=''): res.append(bool(ok)); print(('PASS ' if ok else 'FAIL ') + n, str(x)[:600], flush=True)
async def until(f, t=20):
    e = time.time() + t
    while time.time() < e:
        try:
            v = f(); v = await v if asyncio.iscoroutine(v) else v
            if v: return v
        except Exception: pass
        await asyncio.sleep(.25)
def watch(pg):
    pg.errs = []; pg.on('pageerror', lambda e: pg.errs.append(str(e))); pg.on('console', lambda m: pg.errs.append(m.text) if 'Content Security' in m.text else None); return pg
async def start(p, name, src=SRC, key=True):
    srv, url, d = serve(name, src)
    c = await p.chromium.launch_persistent_context(str(T / 'prof' / name), channel='msedge', headless=True, viewport={'width': 1280, 'height': 860}, args=['--autoplay-policy=no-user-gesture-required', '--mute-audio'])
    g = GH(); await c.route('https://api.github.com/**', g.h); await c.route(re.compile(r'https://fonts\.(googleapis|gstatic)\.com/'), lambda r: r.abort()); pg = watch(c.pages[0])
    if key: await c.add_init_script("if(!localStorage['workmap.key'])localStorage['workmap.key']='test-key'")
    await pg.goto(url); return srv, url, d, c, g, pg
async def getall(pg):
    await pg.click('#bOff'); await pg.click('#oGet'); ok = await until(lambda: pg.locator('.offl .big.ok').count(), 40); await pg.click('[data-x]'); return ok
async def offline(c, g, v): g.on = not v; await c.set_offline(v)
L = '#zm/1/9'
rows = lambda pg: until(lambda: pg.locator('.row[data-b]').count())
cards = lambda pg: until(lambda: pg.locator('.card').count())
IDS = "[...document.querySelectorAll('.mcard.mine')].map(c=>c.dataset.n)"
VALS = "[...document.querySelectorAll('.mcard.mine textarea')].map(t=>t.value)"
has = lambda pg, t: pg.evaluate("t=>document.body.innerText.includes(t)", t)
async def note(pg, text, i=6):  # types only into the box it has just opened
    a = await pg.evaluate(IDS); await pg.locator('.row[data-b]').nth(i).scroll_into_view_if_needed()
    await pg.evaluate("i=>{const t=document.querySelectorAll('.row[data-b] .txt')[i];const r=document.createRange();r.selectNodeContents(t);const s=getSelection();s.removeAllRanges();s.addRange(r);document.dispatchEvent(new MouseEvent('mouseup',{bubbles:true}))}", i)
    await pg.locator('#selbar [data-sa=note]').click(); await until(lambda: pg.evaluate(IDS + ".length>" + str(len(a))), 5)
    k = [z for z in await pg.evaluate(IDS) if z not in a]; assert len(k) == 1, k
    ta = pg.locator(f'.mcard.mine[data-n="{k[0]}"] textarea'); await ta.type(text); return ta
def edit(g, k, f): j = json.loads(g.f[k]); f(j); g.f[k] = J(j)
def phone(g, i, t): x = g.N(); x['notes'][i] = {'lesson': 'zm/B1/S09', 'block': 'b3', 'quote': '', 'text': t, 'tags': [], 'created': '2026-12-31T00:00:00Z', 'updated': '2026-12-31T00:00:00Z'}; g.notes = J(x)

ROUTES = ['', '#zm', '#zm/1/8', '#zm/1/9', '#zm/1/9?t=handout', '#zm/1/9?t=questions', '#zm/1/9?t=files', '#zm/1/L01', '#zm/papers/0', '#mahdaviyat', '#mahdaviyat/1', '#mahdaviyat/1/U1.1', '#mahdaviyat/1/atlas', '#mahdaviyat/other']
async def looks(pg):
    out = {}
    for r in ROUTES:
        await pg.evaluate("h=>{for(const k of ['rm.last','rmt.last'])localStorage.removeItem(k);location.hash=h}", '#notes'); await until(lambda: pg.evaluate("document.querySelector('#view h2').textContent=='My notes'"), 8)
        await pg.evaluate("h=>{for(const k of ['rm.last','rmt.last'])localStorage.removeItem(k);location.hash=h}", r)
        await until(lambda: pg.evaluate("!document.querySelector('#view .loading')&&(document.querySelector('#view h2')||{}).textContent!='My notes'"), 8); await asyncio.sleep(.3)
        out[r] = await pg.evaluate("document.querySelector('#view').innerHTML")
    return out
async def V(p):
    (_, _, _, c1, g1, a), (_, _, _, c2, g2, b) = await asyncio.gather(start(p, 'Vlive', LIVE), start(p, 'Vhere'))
    for g in (g1, g2): phone(g, 'n1', 'a note')
    await asyncio.gather(cards(a), cards(b)); await a.reload(); await b.reload(); await asyncio.gather(cards(a), cards(b)); await getall(b)
    x, y = await asyncio.gather(looks(a), looks(b)); df = [r for r in ROUTES if x[r] != y[r]]
    ck(f'V {len(ROUTES)} kinds of page are the same as on the live page', not df and min(map(len, x.values())) > 300, df)
    await offline(c2, g2, True); await b.reload(); await cards(b); z = await looks(b); df = [r for r in ROUTES if z[r] != x[r]]; ck('V the same with no internet', not df, df)
    ck('V no page errors', not b.errs, b.errs); await c1.close(); await c2.close()
async def A(p):
    srv, url, d, c, g, pg = await start(p, 'A', key=False)
    ck('A no key: asks for one', await until(lambda: pg.locator('#connect').is_visible()))
    await pg.fill('#key', 'test-key'); await pg.click('#keyform button[type=submit]'); ck('A key accepted, library opens', await cards(pg)); await pg.reload(); await cards(pg)
    n = len(json.loads(re.search(r'const FILES = (.*);', (SRC / 'sw.js').read_text(encoding='utf-8'))[1]))
    ck('A page files kept', await until(lambda: pg.evaluate("n=>navigator.serviceWorker.controller&&caches.keys().then(async k=>k.length==1&&(await(await caches.open(k[0])).keys()).length==n)", n)), n)
    ck('A one button downloads everything', await getall(pg)); await offline(c, g, True); await pg.close(); srv.shutdown(); srv.server_close(); pg = watch(await c.new_page()); await pg.goto(url)
    ck('A no internet, page server gone: library opens', await cards(pg)); await pg.goto(url + L); ck('A lesson opens', await rows(pg))
    f = await pg.evaluate("Promise.all(['21px Gulzar','700 21px \"Noto Nastaliq Urdu\"','21px Amiri','21px Vazirmatn','600 14px Geist'].map(async x=>(await document.fonts.load(x,'ابپ Aa1')).length>0&&document.fonts.check(x,'ابپ')))"); ck('A fonts load', all(f), f)
    await pg.click('#bListen'); ck('A audio plays', await until(lambda: pg.evaluate("/^0:0[1-9] \\/ 0:0[1-9]/.test(document.querySelector('#aTime').textContent)"))); await pg.click('#aClose')
    await note(pg, 'offline words'); await pg.close(); pg = watch(await c.new_page()); await pg.goto(url + L)
    ck('A comment typed offline survives closing at once', await until(lambda: pg.evaluate(VALS + ".includes('offline words')"))); ck('A nothing sent yet', g.puts == 0 and 'waiting' in await pg.inner_text('#save'))
    await offline(c, g, False); ck('A back online: comment sent by itself', await until(lambda: any(n['text'] == 'offline words' for n in g.N()['notes'].values()), 25)); ck('A no page errors', not pg.errs, pg.errs); await c.close()
LINES = "[...document.querySelectorAll('.row[data-b]')].map(r=>[r.dataset.b,Math.round(r.getBoundingClientRect().top)]).filter(x=>x[1]>250&&x[1]<860)"
async def still(pg):  # the lines on screen, once fonts and layout have settled
    a = None; await pg.evaluate("document.fonts.ready.then(()=>1)")
    for _ in range(15):
        b = await pg.evaluate(LINES)
        if b == a: return b
        a = b; await asyncio.sleep(1.2)
    return a
async def B(p):  # real one-minute timer, nothing is touched
    srv, url, d, c, g, pg = await start(p, 'B'); await cards(pg); await getall(pg); await pg.goto(url + L); await rows(pg)
    P = "[...document.querySelectorAll('.row[data-b]')].map(r=>[r.dataset.b,Math.round(r.getBoundingClientRect().top)]).filter(x=>x[1]>250&&x[1]<860)"
    await pg.evaluate("document.querySelectorAll('.row[data-b]')[20].scrollIntoView();scrollBy(0,-150)"); a = None
    while (p0 := await pg.evaluate(P)) != a: a = p0; await asyncio.sleep(1)
    edit(g, 'reading/zm/B1/S09.json', lambda j: j.update(title='NEWTITLE')); g.f.update({k: FIX[k] for k in LATER}); phone(g, 'phone1', 'from phone'); t = time.time()
    ck('B open lesson shows new text by itself', await until(lambda: has(pg, 'NEWTITLE'), 75), f'{time.time()-t:.0f}s'); await asyncio.sleep(1); p1 = await pg.evaluate(P)
    ck('B reading place kept', p0 and [x[0] for x in p0] == [x[0] for x in p1] and all(abs(x[1] - y[1]) < 5 for x, y in zip(p0, p1)), (p0[:2], p1[:2]))
    ck('B comment from another device shows', await until(lambda: pg.evaluate(VALS + ".includes('from phone')"), 8)); ck('B new lesson and audio saved by themselves', await until(lambda: pg.evaluate("RMO.have().then(h=>h.has('audio/zm/B1/S10.mp4')&&h.has('reading/zm/B1/S10.json'))"), 20)); ck('B no page errors', not pg.errs, pg.errs); await c.close()
async def C(p):
    srv, url, d, c, g, pg = await start(p, 'C'); await cards(pg); await pg.goto(url + L); await rows(pg); ta = await note(pg, 'first'); await until(lambda: g.puts, 12); edit(g, 'reading/zm/B1/S09.json', lambda j: j.update(title='NEWTITLE'))
    await pg.evaluate("dispatchEvent(new Event('online'))"); await ta.type(' more words typed', delay=250); await asyncio.sleep(2)
    ck('C typing is not interrupted', await pg.evaluate("document.activeElement.value") == 'first more words typed' and not await has(pg, 'NEWTITLE')); await pg.evaluate("document.activeElement.blur()"); ck('C new text shows after typing', await until(lambda: has(pg, 'NEWTITLE'), 15))
    texts = lambda: sorted(n['text'] for n in g.N()['notes'].values()); await until(lambda: texts() == ['first more words typed'], 15); i = list(g.N()['notes'])[0]
    await offline(c, g, True); await ta.click(); await pg.keyboard.press('Control+End'); await pg.keyboard.type(' LAPTOP'); await pg.evaluate("document.activeElement.blur()"); x = g.N(); x['notes'][i].update(text='PHONE', updated='2099-01-01T00:00:00Z'); g.notes = J(x); await offline(c, g, False)
    ck('C changed in two places: both kept', await until(lambda: texts() == ['PHONE', 'first more words typed LAPTOP'], 25), texts()); ck('C no page errors', not pg.errs, pg.errs); await c.close()
async def D(p):
    srv, url, d, c, g, pg = await start(p, 'D'); await cards(pg); await until(lambda: pg.evaluate("!!navigator.serviceWorker.controller")); await pg.reload(); await cards(pg)
    await pg.goto(url + L); await rows(pg); await pg.evaluate("document.querySelectorAll('.row[data-b]')[20].scrollIntoView()"); y = await still(pg); cut = []; loads = []
    pg.on('requestfailed', lambda r: cut.append(r.url) if r.is_navigation_request() else None); pg.on('load', lambda *_: loads.append(1))
    f = d / 'app.js'; t = f.read_text(encoding='utf-8'); f.write_text(t.replace('>Trial</span>', '>TrialTwo</span>'), encoding='utf-8', newline='\n'); stamp(d); good = f.read_bytes(); assert good != t.encode(); f.write_bytes(good + b'//half')
    await pg.evaluate("navigator.serviceWorker.getRegistration().then(r=>r.update()).catch(()=>0)"); await asyncio.sleep(3); ck('D half-published page is refused, old one works', await pg.locator('.trial').inner_text() == 'Trial')
    f.write_bytes(good); ck('D new page version comes in by itself', await until(lambda: pg.evaluate("document.querySelector('.trial').textContent=='TrialTwo'"), 80)); await rows(pg); y2 = await still(pg)
    ck('D same lesson and place after it', await pg.evaluate('location.hash') == L and y and y2 and y[0][0] == y2[0][0] and abs(y[0][1] - y2[0][1]) < 30, (y[:2], y2[:2])); ck('D reloads once only', len(loads) == 1 and not cut, (loads, cut)); ck('D no page errors', not pg.errs, pg.errs); await c.close()
async def E(p):
    srv, url, d, c, g, pg = await start(p, 'E'); await cards(pg); edit(g, 'reading/index.json', lambda i: i['courses'].append(course('newc', 'NEWCOURSE', 'NC')))
    ck('E a new course shows in the open library by itself', await until(lambda: has(pg, 'NEWCOURSE'), 75)); ck('E no page errors', not pg.errs, pg.errs); await c.close()
async def main():
    async with async_playwright() as p:
        for n, r in zip(GROUPS, await asyncio.gather(*[globals()[n](p) for n in GROUPS], return_exceptions=True)):
            if isinstance(r, BaseException): print('FAIL', n, 'stopped:', repr(r)[:600]); res.append(False)
    print(sum(res), 'of', len(res)); sys.exit(0 if all(res) else 1)
asyncio.run(main())
