# 거리 채우기 워커 도구 — 홀별 파는 있는데 거리가 모두 0인 골프장의 거리만 채운다. 지시서: kr/worker/DIST.md
# 사용 (저장소 루트에서):
#   python3 kr/worker/dist.py claim PC이름 [개수]        다음 골프장 맡기 (이미 있는 파·출처·메모도 보여 줌)
#   python3 kr/worker/dist.py submit PC이름 ID 파일.json  검사 → 거리만 넣고 올리기 (파·핸디캡은 바꾸지 않음)
#   python3 kr/worker/dist.py skip PC이름 ID "이유"       거리를 확인 못 함
#   python3 kr/worker/dist.py site PC이름 ID URL        공식 홈페이지 주소 기록
#   python3 kr/worker/dist.py status                     진행 상황
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.dont_write_bytecode = True
import w

D = os.path.join(w.W, 'dist')           # <id>.json 한 개에 맡음·결과를 같이 적는다
STALE_H = 3                             # 맡고 이 시간 넘게 결과가 없으면 다시 배정
os.makedirs(D, exist_ok=True)
def rj(p):
    try: return json.load(open(p, encoding='utf-8'))
    except Exception: return None
def wj(p, d, **k): json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, **k)
def sp(i): return os.path.join(D, i + '.json')

def manual():  # OSM id → (파일, 내용)
    out = {}
    for f in sorted(os.listdir(w.MANUAL)):
        d = rj(os.path.join(w.MANUAL, f)) if f.endswith('.json') else None
        if d and d.get('osm'): out[d['osm']] = (os.path.join(w.MANUAL, f), d)
    return out
def empty(d): return not any(h[2] for rows in d['courses'].values() for h in rows)

def queue():  # 아직 할 골프장 (홈페이지 주소가 있는 곳 먼저)
    M = manual(); T = {t['id']: t for t in w.targets()}
    q = [i for i, (_, d) in M.items() if i in T and empty(d) and (rj(sp(i)) or {}).get('status') not in ('ok', 'skip')]
    return M, T, sorted(q, key=lambda i: 0 if T[i].get('website') or M[i][1].get('website') else 1)

def reset(): w.git('reset', '-q', '--hard', 'origin/main', check=False)

def claim(pc, n=5):
    n = int(n)
    for a in range(6):
        w.sync(); M, T, q = queue(); now = time.time(); mine = []
        for i in q:
            s = rj(sp(i)) or {}
            if s.get('pc') != pc and now - s.get('ts', 0) < STALE_H * 3600: continue
            mine.append(i); wj(sp(i), {'id': i, 'status': 'claimed', 'pc': pc, 'ts': round(now)})
            if len(mine) >= n: break
        if not mine: print('NONE  지금 맡을 골프장이 없어요.'); return
        if w.push(f'kr dist {pc}: 거리 채울 골프장 {len(mine)}곳 맡음', [D]):
            for i in mine:
                d = M[i][1]; r = rj(os.path.join(w.RESULTS, i + '.json')) or {}
                print(json.dumps({**T[i], 'website': T[i].get('website') or d.get('website'), 'name_now': d['name'],
                    'pars': {k: [h[0] for h in v] for k, v in d['courses'].items()}, 'sources': d['sources'], 'note': r.get('note', '')}, ensure_ascii=False))
            return
        reset(); time.sleep(2 + a * 2)
    print('ERROR  맡기 실패. 잠시 뒤 다시 하세요.')

def submit(pc, i, path):
    n = rj(path); w.sync(); M = manual()
    if i not in M: print('ERROR 홀 정보 파일이 없는 ID', i); return
    mp, d = M[i]; errs = []
    if not empty(d): print('SKIP  이미 거리가 있어요'); return
    if not isinstance(n, dict): print('FAIL  JSON 읽기 실패'); return
    for k in ('unit', 'tee', 'sources', 'courses'):
        if not n.get(k): errs.append(f'"{k}" 항목이 없어요')
    if n.get('unit') not in ('m', 'yd'): errs.append('unit 은 "m" 또는 "yd"')
    if not all(str(s).startswith('http') for s in n.get('sources') or []): errs.append('sources 는 http 주소')
    k0 = 0.9144 if n.get('unit') == 'yd' else 1
    cnt = 0
    for cn, rows in (n.get('courses') or {}).items():
        old = d['courses'].get(cn)
        if old is None: errs.append(f'[{cn}] 저장된 코스 이름에 없음: {list(d["courses"])}'); continue
        if len(rows) != len(old): errs.append(f'[{cn}] 홀 수 {len(rows)} ≠ {len(old)}'); continue
        for x, (r, o) in enumerate(zip(rows, old)):
            if not (isinstance(r, list) and len(r) == 2 and isinstance(r[1], (int, float))): errs.append(f'[{cn}] {x+1}번 홀 형식은 [파, 거리]'); continue
            if r[0] != o[0]: errs.append(f'[{cn}] {x+1}번 홀 파 {r[0]} ≠ 저장된 파 {o[0]} — 다른 코스이거나 순서가 다름')
            o[2] = round(r[1] * k0); cnt += o[2] > 0
        if sum(o[2] > 0 for o in old) * 3 < len(old) * 2: errs.append(f'[{cn}] 거리가 있는 홀이 2/3보다 적어요')
    if not errs:
        d['unit'] = 'm'; d['tee'] = n['tee'] + (' · yd→m 환산' if k0 != 1 else '')
        d['sources'] = list(dict.fromkeys(d['sources'] + n['sources']))
        t = os.path.join(w.TMP, i + '.dist-check.json'); os.makedirs(w.TMP, exist_ok=True); wj(t, {'id': i, **d}); errs, _ = w.check(t)
    if errs:
        for e in errs: print('오류', e)
        print('FAIL  원본을 다시 확인하고, 확신이 없으면 skip'); return
    wj(mp, d); wj(sp(i), {'id': i, 'status': 'ok', 'pc': pc, 'ts': round(time.time()), 'filled': cnt, 'note': n.get('note', '')}, indent=1)
    if w.push(f'kr dist {pc}: {d["name"]} 거리', [mp, sp(i)]): print('DONE', d['name'], cnt, '홀')
    else: reset(); print('PUSH-FAIL  다시 submit 하세요')

def skip(pc, i, note):
    w.sync()
    if i not in manual(): print('ERROR 홀 정보 파일이 없는 ID', i); return
    wj(sp(i), {'id': i, 'status': 'skip', 'pc': pc, 'ts': round(time.time()), 'note': note}, indent=1)
    if w.push(f'kr dist {pc}: {i} 거리 확인 못 함', [sp(i)]): print('DONE')
    else: reset(); print('PUSH-FAIL  다시 skip 하세요')

def site(pc, i, url):  # 공식 홈페이지 주소만 기록 (앱의 홈페이지 링크)
    if not url.startswith(('http://', 'https://')) or any(x in url for x in ('hole19', 'golfpass', '18birdies', 'golfingrecord', 'papahun', 'naver.', 'kakao', 'tistory')): print('FAIL  공식 홈페이지 주소(http...)만'); return
    w.sync(); M = manual()
    if i not in M: print('ERROR 홀 정보 파일이 없는 ID', i); return
    mp, d = M[i]; d['website'] = url; wj(mp, d)
    if w.push(f'kr dist {pc}: {d["name"]} 홈페이지', [mp]): print('DONE')
    else: reset(); print('PUSH-FAIL  다시 하세요')

def status():
    w.sync(); _, _, q = queue(); S = [rj(os.path.join(D, f)) or {} for f in os.listdir(D) if f.endswith('.json')]
    print(f'남음 {len(q)}곳 · 채움 {sum(s.get("status") == "ok" for s in S)}곳 · 확인 못 함 {sum(s.get("status") == "skip" for s in S)}곳')

if __name__ == '__main__':
    a = sys.argv[1:]; f = {'claim': claim, 'submit': submit, 'skip': skip, 'site': site, 'status': status}.get(a[0] if a else '')
    f(*a[1:]) if f else print('사용법은 파일 맨 위를 보세요')
