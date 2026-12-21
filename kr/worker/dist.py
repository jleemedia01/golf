# 빈칸 채우기 워커 도구 — 거리가 비어 있는 코스의 거리와, 27·36홀에서 통째로 빠진 9홀 코스를 채운다. 지시서: kr/worker/DIST.md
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

# 올리기(push)마다 앱 배포가 처음부터 다시 시작되므로, 결과는 커밋만 해 두고 맡은 묶음이 다 끝났을 때(또는 다음 claim 때) 한 번에 올린다.
# [skip ci]: 데이터 만들기는 kr-build.yml 이 20분마다 모아서 한다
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
def total():  # OSM id → 골프장 전체 홀 수
    return {c['osm']: c.get('holes') or 0 for c in rj(os.path.join(w.ROOT, 'kr', 'courses.json'))['courses'] if c.get('osm')}
def need(i, d, tot):  # (거리가 비어 있는 코스 이름들, 빠진 홀 수)
    e = [k for k, v in d['courses'].items() if not any(h[2] for h in v)]
    return e, max(0, max(tot.get(i, 0), d.get('holesTotal') or 0) - sum(len(v) for v in d['courses'].values()))

def queue(pc='CLOUD'):  # 아직 할 골프장 (홈페이지 주소가 있는 곳 먼저). PC 는 클라우드가 못 채운 곳을 한 번 더 본다
    M = manual(); T = {t['id']: t for t in w.targets()}; tot = total(); cloud = pc.upper().startswith('CLOUD')
    def done(s): return s.get('status') in ('ok', 'skip') and (cloud or not str(s.get('pc', '')).upper().startswith('CLOUD'))
    q = [i for i, (_, d) in M.items() if i in T and any(need(i, d, tot)) and not done(rj(sp(i)) or {})]
    return M, T, sorted(q, key=lambda i: 0 if T[i].get('website') or M[i][1].get('website') else 1)

def pushall():
    for a in range(6):
        if w.git('push', '-q', 'origin', 'HEAD:main', check=False).returncode == 0: return True
        if w.git('pull', '--rebase', '-q', 'origin', 'main', check=False).returncode: w.git('rebase', '--abort', check=False)
        time.sleep(1 + a)
    return False
def keep(pc, msg, paths):  # 결과 저장: 이 PC가 맡은 곳이 더 남아 있으면 커밋만, 마지막이면 모아서 올림
    w.git('add', *paths)
    if w.git('diff', '--cached', '--quiet', check=False).returncode: w.git('commit', '-q', '-m', msg)
    if any(s.get('status') == 'claimed' and s.get('pc') == pc for s in (rj(sp(f[:-5])) or {} for f in os.listdir(D) if f.endswith('.json'))): return True
    if pushall(): return True
    print('(지금은 못 올렸어요. 이 컴퓨터에 저장해 뒀고 다음 claim 때 다시 올려요)'); return True

def reset(): w.git('reset', '-q', '--hard', 'origin/main', check=False)

def claim(pc, n=5):
    n = int(n); prev = {}
    w.sync()
    if w.git('log', '--oneline', 'origin/main..HEAD').stdout.strip() and not pushall(): print('ERROR  앞서 저장한 결과를 못 올렸어요. 잠시 뒤 다시 하세요.'); return
    for a in range(6):
        w.sync(); M, T, q = queue(pc); tot = total(); now = time.time(); mine = []
        for i in q:
            s = rj(sp(i)) or {}
            if s.get('status') == 'claimed' and s.get('pc') != pc and now - s.get('ts', 0) < STALE_H * 3600: continue
            mine.append(i); prev[i] = s.get('note', ''); wj(sp(i), {'id': i, 'status': 'claimed', 'pc': pc, 'ts': round(now)})
            if len(mine) >= n: break
        if not mine: print('NONE  지금 맡을 골프장이 없어요.'); return
        if w.push(f'[skip ci] kr dist {pc}: 거리 채울 골프장 {len(mine)}곳 맡음', [D]):
            for i in mine:
                d = M[i][1]; em, ms = need(i, d, tot); r = rj(os.path.join(w.RESULTS, i + '.json')) or {}
                print(json.dumps({**T[i], 'website': T[i].get('website') or d.get('website'), 'name_now': d['name'],
                    '거리_빈_코스': em, '빠진_홀': ms, 'pars': {k: [h[0] for h in v] for k, v in d['courses'].items()}, 'sources': d['sources'], 'note': r.get('note', ''), 'last': prev.get(i, '')}, ensure_ascii=False))
            return
        reset(); time.sleep(2 + a * 2)
    print('ERROR  맡기 실패. 잠시 뒤 다시 하세요.')

def submit(pc, i, path):
    n = rj(path); w.sync(); M = manual()
    if i not in M: print('ERROR 홀 정보 파일이 없는 ID', i); return
    mp, d = M[i]; errs = []
    em, ms = need(i, d, total()); added = 0
    if not isinstance(n, dict): print('FAIL  JSON 읽기 실패'); return
    for k in ('unit', 'tee', 'sources', 'courses'):
        if not n.get(k): errs.append(f'"{k}" 항목이 없어요')
    if n.get('unit') not in ('m', 'yd'): errs.append('unit 은 "m" 또는 "yd"')
    if not all(str(s).startswith('http') for s in n.get('sources') or []): errs.append('sources 는 http 주소')
    k0 = 0.9144 if n.get('unit') == 'yd' else 1
    cnt = 0
    for cn, rows in (n.get('courses') or {}).items():
        old = d['courses'].get(cn)
        if old is None:  # 빠져 있던 9홀 코스 추가: 홀은 [파, 거리(모르면 0)] 또는 [파, 거리, 핸디캡]
            if cn not in (n.get('add') or []): errs.append(f'[{cn}] 저장된 코스 이름에 없음: {list(d["courses"])} (새로 넣는 코스면 "add" 에 이름을 적기)'); continue
            if len(rows) != 9 or not all(isinstance(x, list) and len(x) in (2, 3) for x in rows): errs.append(f'[{cn}] 추가 코스는 9홀, 홀은 [파, 거리]'); continue
            if [x[0] for x in rows] in [[h[0] for h in v[a:a + 9]] for v in d['courses'].values() for a in range(0, len(v), 9)] and not n.get('same_ok'): errs.append(f'[{cn}] 파 순서가 이미 있는 코스와 똑같아요 — 같은 코스인지 확인 (정말 다른 코스면 "same_ok": true)'); continue
            added += 9; d['courses'][cn] = [[x[0], x[2] if len(x) > 2 else 0, round(x[1] * k0)] for x in rows]; cnt += sum(x[1] > 0 for x in rows); continue
        if cn not in em: errs.append(f'[{cn}] 이미 거리가 있는 코스는 바꾸지 않아요'); continue
        if len(rows) != len(old): errs.append(f'[{cn}] 홀 수 {len(rows)} ≠ {len(old)}'); continue
        for x, (r, o) in enumerate(zip(rows, old)):
            if not (isinstance(r, list) and len(r) == 2 and isinstance(r[1], (int, float))): errs.append(f'[{cn}] {x+1}번 홀 형식은 [파, 거리]'); continue
            if r[0] != o[0]: errs.append(f'[{cn}] {x+1}번 홀 파 {r[0]} ≠ 저장된 파 {o[0]} — 다른 코스이거나 순서가 다름')
            o[2] = round(r[1] * k0); cnt += o[2] > 0
        if sum(o[2] > 0 for o in old) * 3 < len(old) * 2: errs.append(f'[{cn}] 거리가 있는 홀이 2/3보다 적어요')
    if added > ms: errs.append(f'추가한 홀 {added} > 빠진 홀 {ms} — 전체 홀 수를 다시 확인')
    if not cnt and not added: errs.append('채운 내용이 없어요')
    if not errs:
        t0 = d.get('tee') or ''
        if cnt: t1 = n['tee'] + (' · yd→m 환산' if k0 != 1 else ''); d['tee'] = t1 if not t0 or '미확인' in t0 and len(em) == len(d['courses']) - added // 9 else t0 if t0 == t1 else f"{t0} / {'·'.join(n['courses'])}: {t1}"
        d['sources'] = list(dict.fromkeys(d['sources'] + n['sources']))
        t = os.path.join(w.TMP, i + '.dist-check.json'); os.makedirs(w.TMP, exist_ok=True); wj(t, {'id': i, **d}); errs, _ = w.check(t)
    if errs:
        for e in errs: print('오류', e)
        print('FAIL  원본을 다시 확인하고, 확신이 없으면 skip'); return
    wj(mp, d); wj(sp(i), {'id': i, 'status': 'ok' if cnt else 'part', 'pc': pc, 'ts': round(time.time()), 'filled': cnt, 'added': added, 'note': n.get('note', '')}, indent=1)
    if keep(pc, f'[skip ci] kr dist {pc}: {d["name"]} 거리', [mp, sp(i)]): print('DONE', d['name'], '거리', cnt, '홀 · 새 코스', added, '홀')
    else: reset(); print('PUSH-FAIL  다시 submit 하세요')

def skip(pc, i, note):
    w.sync()
    if i not in manual(): print('ERROR 홀 정보 파일이 없는 ID', i); return
    wj(sp(i), {'id': i, 'status': 'skip', 'pc': pc, 'ts': round(time.time()), 'note': note}, indent=1)
    if keep(pc, f'[skip ci] kr dist {pc}: {i} 거리 확인 못 함', [sp(i)]): print('DONE')
    else: reset(); print('PUSH-FAIL  다시 skip 하세요')

def site(pc, i, url):  # 공식 홈페이지 주소만 기록 (앱의 홈페이지 링크)
    if not url.startswith(('http://', 'https://')) or any(x in url for x in ('hole19', 'golfpass', '18birdies', 'golfingrecord', 'papahun', 'naver.', 'kakao', 'tistory')): print('FAIL  공식 홈페이지 주소(http...)만'); return
    w.sync(); M = manual()
    if i not in M: print('ERROR 홀 정보 파일이 없는 ID', i); return
    mp, d = M[i]; d['website'] = url; wj(mp, d)
    if keep(pc, f'[skip ci] kr dist {pc}: {d["name"]} 홈페이지', [mp]): print('DONE')
    else: reset(); print('PUSH-FAIL  다시 하세요')

def left(pc): w.sync(); print(len(queue(pc)[2]))

def status():
    w.sync(); _, _, q = queue(); S = [rj(os.path.join(D, f)) or {} for f in os.listdir(D) if f.endswith('.json')]
    print(f'남음 {len(q)}곳 · 채움 {sum(s.get("status") == "ok" for s in S)}곳 · 확인 못 함 {sum(s.get("status") == "skip" for s in S)}곳')

if __name__ == '__main__':
    a = sys.argv[1:]; f = {'claim': claim, 'submit': submit, 'skip': skip, 'site': site, 'status': status, 'left': left}.get(a[0] if a else '')
    f(*a[1:]) if f else print('사용법은 파일 맨 위를 보세요')
