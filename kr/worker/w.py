# 골프장 홀 정보 수집 워커 도구 (워커 PC에서 Claude Code가 사용)
# 사용 (저장소 루트에서):
#   python kr/worker/w.py claim PC이름 [개수]      다음 골프장 맡기 (git 으로 다른 PC와 겹치지 않게)
#   python kr/worker/w.py page URL                 웹페이지의 제목·본문 일부·링크·이미지 주소 보기
#   python kr/worker/w.py img URL [파일이름]        이미지 내려받기 → kr/worker/tmp/ (Read 로 열어서 읽기)
#   python kr/worker/w.py check 파일.json           홀 정보 파일 검사만
#   python kr/worker/w.py submit PC이름 ID 파일.json  검사 → kr/data/manual/ 에 넣고 올리기
#   python kr/worker/w.py skip PC이름 ID 상태 "메모"   정보 없음 처리 (상태: no-site | no-info | not-golf | review)
#   python kr/worker/w.py status                   전체 진행 상황
#   python kr/worker/w.py left PC이름                이 PC가 할 남은 골프장 수
import sys, os, json, re, time, subprocess, urllib.request, urllib.parse, html, ssl, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W = os.path.join(ROOT, 'kr', 'worker')
CLAIMS, RESULTS, TMP = os.path.join(W, 'claims'), os.path.join(W, 'results'), os.path.join(W, 'tmp')
MANUAL = os.path.join(ROOT, 'kr', 'data', 'manual')
STALE_H = 12  # 맡고 나서 이 시간 넘게 결과가 없으면 다른 PC가 다시 맡을 수 있음
for d in (CLAIMS, RESULTS, TMP): os.makedirs(d, exist_ok=True)
try: sys.stdout.reconfigure(encoding='utf-8')
except Exception: pass

def git(*a, check=True):
    r = subprocess.run(['git', *a], cwd=ROOT, capture_output=True, text=True, encoding='utf-8', errors='replace')
    if check and r.returncode: raise RuntimeError('git ' + ' '.join(a) + '\n' + r.stdout + r.stderr)
    return r

def sync():
    for i in range(5):
        r = git('pull', '--rebase', '-q', 'origin', 'main', check=False)
        if r.returncode == 0: return
        git('rebase', '--abort', check=False); time.sleep(2 + i * 2)
    raise RuntimeError('git pull 실패: ' + r.stderr)

def push(msg, paths):
    git('add', *paths)
    if git('diff', '--cached', '--quiet', check=False).returncode == 0: return True
    git('commit', '-q', '-m', msg)
    for i in range(6):
        r = git('push', '-q', 'origin', 'HEAD:main', check=False)
        if r.returncode == 0: return True
        if '403' in r.stderr or 'denied' in r.stderr.lower() or 'not permitted' in r.stderr.lower():
            raise SystemExit('PUSH-DENIED  이 환경에서는 저장소에 올릴 권한이 없어요: ' + r.stderr.strip()[:200])
        r = git('pull', '--rebase', '-q', 'origin', 'main', check=False)
        if r.returncode:
            git('rebase', '--abort', check=False); return False
        time.sleep(1 + i)
    return False

def targets(): return json.load(open(os.path.join(W, 'targets.json'), encoding='utf-8'))['targets']
def done_ids(pc='CLOUD'):
    # PC(공식 사이트가 열리는 곳)에서는 클라우드가 '확인 필요'로 넘긴 곳을 한 번 더 본다. PC가 한 번 보면 끝.
    on_pc = not pc.upper().startswith('CLOUD')
    out = set()
    for f in os.listdir(RESULTS):
        if not f.endswith('.json'): continue
        try: r = json.load(open(os.path.join(RESULTS, f), encoding='utf-8'))
        except Exception: continue
        if on_pc and r.get('status') == 'review' and str(r.get('pc', '')).upper().startswith('CLOUD'): continue
        if r.get('status') == 'review' and r.get('round', 1) < 2: continue  # 확인 필요는 '파만 넣기' 규칙으로 한 번 더
        out.add(f[:-5])
    return out

def claim(pc, n=5):
    n = int(n)
    for attempt in range(6):
        sync()
        done = done_ids(pc); now = time.time(); mine = []
        order = sorted(targets(), key=lambda t: (0 if os.path.exists(os.path.join(RESULTS, t['id'] + '.json')) else 1, 0 if t.get('website') else 1))
        for t in order:
            if t['id'] in done: continue
            cf = os.path.join(CLAIMS, t['id'] + '.txt')
            if os.path.exists(cf):
                who, ts = (open(cf, encoding='utf-8').read().split('|') + ['0'])[:2]
                rp = os.path.join(RESULTS, t['id'] + '.json')
                if os.path.exists(rp):  # 확인 필요로 끝난 곳: 결과보다 오래된 맡음 표시는 무시
                    try: rts = json.load(open(rp, encoding='utf-8')).get('ts', 0)
                    except Exception: rts = 0
                    if float(ts or 0) <= rts or not rts: ts = '0'
                if who.strip() == pc: mine.append(t); continue  # 내가 맡았던 것 이어서
                if now - float(ts or 0) < STALE_H * 3600: continue
            mine.append(t)
            open(cf, 'w', encoding='utf-8').write(f'{pc}|{now:.0f}')
            if len(mine) >= n: break
        if not mine:
            print('NONE  남은 골프장이 없어요. 끝!'); return
        if push(f'kr worker {pc}: 골프장 {len(mine)}곳 맡음', [CLAIMS]):
            for t in mine[:n]: print(json.dumps(t, ensure_ascii=False))
            return
        git('reset', '-q', '--hard', 'origin/main', check=False); time.sleep(3 + attempt * 3)
    print('ERROR  맡기 실패(다른 PC와 계속 겹침). 잠시 뒤 다시 하세요.')

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36'}
def fetch(url, timeout=25):
    ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE  # 오래된 골프장 사이트 인증서 문제 대비 (읽기 전용)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
        return r.read(), r.headers.get_content_charset(), r.geturl(), r.headers.get('Content-Type', '')

def decode(b, cs):
    for enc in [cs, 'utf-8', 'cp949']:
        if not enc: continue
        try: return b.decode(enc)
        except Exception: pass
    return b.decode('utf-8', 'replace')

def page(url):
    b, cs, final, ct = fetch(url)
    m = re.search(rb'charset=["\']?([\w-]+)', b[:3000])
    s = decode(b, cs or (m and m.group(1).decode()))
    base = final
    title = re.search(r'<title[^>]*>(.*?)</title>', s, re.S | re.I)
    print('URL  ', final); print('TITLE', html.unescape(title.group(1).strip()) if title else '')
    frames = re.findall(r'<i?frame[^>]+src=["\']([^"\']+)', s, re.I)
    for f in frames: print('FRAME', urllib.parse.urljoin(base, f))
    txt = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', s, flags=re.S | re.I)
    txt = html.unescape(re.sub(r'<[^>]+>', ' ', txt)); txt = re.sub(r'\s+', ' ', txt)
    print('TEXT ', txt[:3000])
    seen = set()
    for href, label in re.findall(r'<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', s, re.S | re.I):
        u = urllib.parse.urljoin(base, html.unescape(href)); lab = re.sub(r'<[^>]+>|\s+', ' ', label).strip()
        if u in seen or u.startswith(('javascript', 'mailto', 'tel')): continue
        seen.add(u); print('LINK ', lab[:40], '|', u)
    for src in re.findall(r'<img[^>]+src=["\']([^"\']+)', s, re.I):
        print('IMG  ', urllib.parse.urljoin(base, html.unescape(src)))
    for src in re.findall(r'background(?:-image)?\s*:\s*url\(["\']?([^"\')]+)', s, re.I):
        print('BGIMG', urllib.parse.urljoin(base, src))

def img(url, name=None):
    b, cs, final, ct = fetch(url)
    ext = os.path.splitext(urllib.parse.urlparse(final).path)[1].lower()
    if ext not in ('.png', '.jpg', '.jpeg', '.gif', '.webp'): ext = '.' + (ct.split('/')[-1].split(';')[0] if 'image' in ct else 'png')
    name = (name or re.sub(r'[^A-Za-z0-9._-]', '_', os.path.basename(urllib.parse.urlparse(final).path))[:60] or 'img')
    if not name.lower().endswith(ext): name += ext
    p = os.path.join(TMP, name); open(p, 'wb').write(b)
    try:  # 너무 큰 그림은 읽기 좋게 줄임 (Pillow 있으면)
        from PIL import Image
        im = Image.open(p); w, h = im.size; print('SIZE', w, 'x', h)
        if max(w, h) > 2400:
            im.thumbnail((2400, 2400)); im.convert('RGB').save(p.rsplit('.', 1)[0] + '.jpg', quality=90); p = p.rsplit('.', 1)[0] + '.jpg'
    except Exception: pass
    print('SAVED', p)

LIM = {3: (70, 260), 4: (220, 500), 5: (380, 650), 6: (480, 750)}  # 미터
def check(path):
    errs, warns = [], []
    try: d = json.load(open(path, encoding='utf-8'))
    except Exception as e: return [f'JSON 읽기 실패: {e}'], []
    for k in ('id', 'name', 'unit', 'tee', 'sources', 'courses'):
        if k not in d: errs.append(f'"{k}" 항목이 없어요')
    if errs: return errs, warns
    if d['unit'] not in ('m', 'yd'): errs.append('unit 은 "m" 또는 "yd"')
    if not d['sources'] or not all(str(s).startswith('http') for s in d['sources']): errs.append('sources 에 실제로 본 페이지 주소(http...)를 넣어야 해요')
    if not isinstance(d['courses'], dict) or not d['courses']: errs.append('courses 가 비어 있어요'); return errs, warns
    for cn, rows in d['courses'].items():
        if len(rows) not in (9, 18): errs.append(f'[{cn}] 홀 수 {len(rows)} — 9 또는 18이어야 해요'); continue
        for i, r in enumerate(rows):
            if not (isinstance(r, list) and len(r) == 3): errs.append(f'[{cn}] {i+1}번 홀 형식은 [파, 핸디캡, 거리]'); break
            par, hc, dist = r
            if par not in (3, 4, 5, 6): errs.append(f'[{cn}] {i+1}번 홀 파 {par}?')
            if hc not in (0, None) and not (isinstance(hc, int) and 1 <= hc <= 18): errs.append(f'[{cn}] {i+1}번 홀 핸디캡 {hc}? (없으면 0)')
            if not isinstance(dist, (int, float)) or dist < 0: errs.append(f'[{cn}] {i+1}번 홀 거리 {dist}? (모르면 0)'); continue
            if dist == 0: continue  # 거리 미확인 — 파만 넣기
            m = dist if d['unit'] == 'm' else dist * 0.9144
            lo, hi = LIM.get(par, (0, 9999))
            if d.get('short') is True and par == 3: lo = 30
            if not lo <= m <= hi: errs.append(f'[{cn}] {i+1}번 홀 파{par}인데 {round(m)}m — 단위(m/yd)나 숫자를 다시 확인')
        pars = [r[0] for r in rows if isinstance(r, list) and r]
        tot = sum(p for p in pars if isinstance(p, int))
        n9 = len(rows) // 9
        lo9 = 27 if d.get('short') is True else 32  # "short": true = 파3 전용·숏코스
        if not (lo9 * n9 <= tot <= 38 * n9): errs.append(f'[{cn}] 파 합계 {tot} — {len(rows)}홀이면 보통 {35*n9}~{36*n9}')
        hcs = [r[1] for r in rows if isinstance(r, list) and len(r) == 3 and r[1]]
        if hcs and len(set(hcs)) != len(hcs): warns.append(f'[{cn}] 핸디캡 번호가 겹쳐요 (9홀 코스를 홀수/짝수로 매기는 곳이면 괜찮아요)')
    return errs, warns

def cmd_check(path):
    e, w = check(path)
    for x in w: print('주의', x)
    for x in e: print('오류', x)
    print('OK' if not e else 'FAIL'); return not e

def result(pc, tid, status, note, extra=None):
    p0 = os.path.join(RESULTS, tid + '.json'); prev = {}
    try: prev = json.load(open(p0, encoding='utf-8'))
    except Exception: pass
    rec = {'id': tid, 'status': status, 'pc': pc, 'note': note, 'at': datetime.datetime.now().isoformat(timespec='seconds'), 'round': prev.get('round', 1) + 1 if prev else 1, 'ts': round(time.time())}
    if extra: rec.update(extra)
    p = os.path.join(RESULTS, tid + '.json'); json.dump(rec, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1); return p

def submit(pc, tid, path):
    t = next((x for x in targets() if x['id'] == tid), None)
    if not t: print('ERROR 목록에 없는 ID', tid); return
    e, w = check(path)
    for x in w: print('주의', x)
    if e:
        for x in e: print('오류', x)
        print('FAIL  고쳐서 다시 submit 하거나, 확신이 없으면 skip ... review 로 넘기세요'); return
    d = json.load(open(path, encoding='utf-8'))
    if d['unit'] == 'yd':  # 저장은 항상 미터로 (야드 표기는 ×0.9144 반올림)
        has = False
        for v in d['courses'].values():
            for h in v:
                if len(h) > 2 and h[2]: h[2] = round(h[2] * 0.9144); has = True
        d['unit'] = 'm'
        if has: d['tee'] = (d.get('tee') or '') + ' · yd→m 환산'
    out = {'match': d.get('match') or t['name'].replace(' ', '')[:20], 'osm': tid, 'name': d['name'], 'unit': d['unit'], 'tee': d['tee'],
           'sources': d['sources'], 'courses': d['courses'], 'by': f'worker:{pc}'}
    if d.get('holesTotal'): out['holesTotal'] = d['holesTotal']
    if d.get('website'): out['website'] = d['website']
    sync()
    mp = os.path.join(MANUAL, 'w-' + tid + '.json')
    json.dump(out, open(mp, 'w', encoding='utf-8'), ensure_ascii=False)
    rp = result(pc, tid, 'ok', d.get('note', ''), {'holes': sum(len(r) for r in d['courses'].values())})
    ok = push(f'kr worker {pc}: {t["name"]} 홀 정보', [mp, rp])
    print('DONE' if ok else 'PUSH-FAIL  나중에 다시 submit 하세요', t['name'])

def skip(pc, tid, status, note=''):
    if status not in ('no-site', 'no-info', 'not-golf', 'review'): print('상태는 no-site | no-info | not-golf | review'); return
    sync(); rp = result(pc, tid, status, note)
    ok = push(f'kr worker {pc}: {tid} {status}', [rp]); print('DONE' if ok else 'PUSH-FAIL')

def left(pc):
    sync(); done = done_ids(pc); print(sum(t['id'] not in done for t in targets()))

def status():
    sync(); T = targets(); R = {}
    for f in os.listdir(RESULTS):
        if f.endswith('.json'):
            r = json.load(open(os.path.join(RESULTS, f), encoding='utf-8')); R[r['id']] = r
    from collections import Counter
    c = Counter(r['status'] for r in R.values()); pcs = Counter(r['pc'] for r in R.values())
    print(f'전체 {len(T)}곳 · 끝남 {len(R)}곳 · 남음 {len(T) - len(R)}곳'); print('결과', dict(c)); print('PC별', dict(pcs))

if __name__ == '__main__':
    a = sys.argv[1:]
    if not a: print(__doc__ or open(__file__, encoding='utf-8').read()[:900]); sys.exit()
    c, r = a[0], a[1:]
    if c == 'claim': claim(*r)
    elif c == 'page': page(r[0])
    elif c == 'img': img(*r)
    elif c == 'check': sys.exit(0 if cmd_check(r[0]) else 1)
    elif c == 'submit': submit(*r)
    elif c == 'skip': skip(*r)
    elif c == 'status': status()
    elif c == 'left': left(r[0])
    else: print('모르는 명령', c)
