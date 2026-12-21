# kr/data/osm_raw.json (+ kr/data/manual/*.json) → kr/courses.json, kr/courses/<slug>.json
# 공략 문구는 이 스크립트가 홀의 사실(파·거리·도그레그·벙커/해저드 위치)만으로 직접 만든다 (src: generated).
# 사용: python3 kr/tools/build.py   (저장소 루트에서)
import json, math, os, re, glob, hashlib, collections

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
KR = os.path.join(ROOT, 'kr')
raw = json.load(open(os.path.join(KR, 'data', 'osm_raw.json'), encoding='utf-8'))

# ---------- 기하 ----------
def dist(a, b):
    la = math.radians((a[0] + b[0]) / 2)
    return math.hypot((a[0] - b[0]) * 111320, (a[1] - b[1]) * 111320 * math.cos(la))

def xy(o, p):  # p 를 o 기준 로컬 미터 좌표로
    la = math.radians(o[0])
    return ((p[1] - o[1]) * 111320 * math.cos(la), (p[0] - o[0]) * 111320)

def along(tee, green, p):
    """tee→green 선 기준: (앞으로 간 거리, 옆 거리 +오른쪽 / -왼쪽)"""
    gx, gy = xy(tee, green); px, py = xy(tee, p)
    L = math.hypot(gx, gy) or 1
    ux, uy = gx / L, gy / L
    fwd = px * ux + py * uy
    lat = px * uy - py * ux  # 진행방향 기준 오른쪽 +
    return fwd, lat

def polylen(g):
    return sum(dist(g[i], g[i + 1]) for i in range(len(g) - 1))

# ---------- 지역 ----------
SIDO_FIX = {'서울특별시': '서울', '부산광역시': '부산', '대구광역시': '대구', '인천광역시': '인천', '광주광역시': '광주',
            '대전광역시': '대전', '울산광역시': '울산', '세종특별자치시': '세종', '경기도': '경기', '강원도': '강원',
            '강원특별자치도': '강원', '충청북도': '충북', '충청남도': '충남', '전라북도': '전북', '전북특별자치도': '전북',
            '전라남도': '전남', '경상북도': '경북', '경상남도': '경남', '제주특별자치도': '제주', '전남광주통합특별시': '전남'}
# 시도 대략 경계 (지역 질의가 실패했을 때만 쓰는 근사)
def sido_guess(lat, lon):
    if lat < 33.7: return '제주'
    return ''

EXCL = re.compile(r'연습장|드라이빙|레인지|range|스크린|골프존(?!카운티)|인도어|실내|퍼팅|미니|파크골프|park ?golf|게이트볼|시뮬|연습', re.I)

def clean_name(t):
    n = t.get('name:ko') or t.get('name') or ''
    return n.strip()

def slugify(c):
    en = (c['tags'].get('name:en') or '').lower()
    en = re.sub(r'[^a-z0-9]+', '-', en).strip('-')
    base = en[:40] if en else ''
    return (base + '-' if base else '') + c['id']

# ---------- 홀 → 골프장 배정 ----------
courses = []
for c in raw['courses']:
    t = c['tags']
    name = clean_name(t)
    if t.get('golf') == 'driving_range' or EXCL.search(name + ' ' + t.get('name:en', '')):
        continue
    bb = c.get('bb')
    if not c.get('c') and bb: c['c'] = [round((bb[0] + bb[2]) / 2, 6), round((bb[1] + bb[3]) / 2, 6)]
    if not c.get('c'): continue
    area = 0
    if bb:
        area = dist((bb[0], bb[1]), (bb[2], bb[1])) * dist((bb[0], bb[1]), (bb[0], bb[3])) / 1e6
    c['area'] = area
    c['small'] = bool(area and area < 0.06)
    courses.append(c)

def inside(bb, p, pad=0.0007):
    return bb and bb[0] - pad <= p[0] <= bb[2] + pad and bb[1] - pad <= p[1] <= bb[3] + pad

holes_by = collections.defaultdict(list)
for h in raw['holes']:
    g = h['g']
    if len(g) < 2: continue
    mid = g[len(g) // 2]
    cand = [c for c in courses if inside(c.get('bb'), mid)]
    if not cand:
        cand = sorted(courses, key=lambda c: dist(c['c'], mid))[:1]
        if dist(cand[0]['c'], mid) > 2500: continue
    best = min(cand, key=lambda c: (c['area'] or 99, dist(c['c'], mid))) if len(cand) > 1 else cand[0]
    # 큰 윤곽 안에 작은 윤곽(코스 일부)이 겹치면 이름 있는 쪽 우선
    named = [c for c in cand if clean_name(c['tags'])]
    if named and not clean_name(best['tags']):
        best = min(named, key=lambda c: c['area'] or 99)
    holes_by[best['id']].append(h)

# 피처 격자 색인
grid = collections.defaultdict(list)
for f in raw['features']:
    grid[(round(f[1], 2), round(f[2], 2))].append(f)
def near_feats(p, r=400):
    out = []
    for dla in (-0.01, 0, 0.01):
        for dlo in (-0.01, 0, 0.01):
            for f in grid.get((round(p[0] + dla, 2), round(p[1] + dlo, 2)), []):
                if dist(p, (f[1], f[2])) <= r: out.append(f)
    return out

def num(s):
    if s is None: return None
    m = re.search(r'\d+(\.\d+)?', str(s))
    return float(m.group()) if m else None

def hole_facts(h):
    t = h['tags']; g = h['g']
    tee, end = g[0], g[-1]
    # 그린 중심: 끝점 가까운 green
    greens = [f for f in near_feats(end, 80) if f[0] == 'green']
    gc = min(greens, key=lambda f: dist(end, (f[1], f[2]))) if greens else None
    green = (gc[1], gc[2]) if gc and dist(end, (gc[1], gc[2])) < 60 else end
    par = num(t.get('par'))
    par = int(par) if par and 3 <= par <= 6 else None
    L = polylen(g)
    dtag = num(t.get('dist') or t.get('distance') or t.get('length'))
    unit = 'm'
    if dtag and re.search(r'y', str(t.get('dist') or t.get('distance') or ''), re.I):
        dtag = dtag * 0.9144; unit = 'yd'
    m = None; msrc = None
    if dtag and 60 <= dtag <= 700:
        m = round(dtag); msrc = 'osm:dist'
    elif 60 <= L <= 700:
        ok = {3: (70, 250), 4: (230, 480), 5: (390, 630)}.get(par, (60, 700))
        if ok[0] <= L <= ok[1]:
            m = round(L / 5) * 5; msrc = 'osm:geometry'  # 지도 선 길이(근사)
    # 도그레그: 경유점의 옆 거리
    bend = None
    if len(g) >= 3:
        lats = [along(tee, green, p) for p in g[1:-1]]
        mx = max(lats, key=lambda a: abs(a[1]))
        straight = dist(tee, green)
        if abs(mx[1]) > max(18, 0.07 * straight):
            bend = {'side': 'R' if mx[1] > 0 else 'L', 'at': round(mx[0]), 'off': round(abs(mx[1]))}
    # 해저드
    hz = []
    total = dist(tee, green)
    for f in near_feats(((tee[0] + green[0]) / 2, (tee[1] + green[1]) / 2), total / 2 + 120):
        kind = f[0]
        if kind not in ('bunker', 'water_hazard', 'lateral_water_hazard', 'out_of_bounds'): continue
        fw, lt = along(tee, green, (f[1], f[2]))
        if fw < -10 or fw > total + 45 or abs(lt) > 55: continue
        hz.append({'k': kind, 'fwd': round(fw), 'lat': round(lt), 'p': [f[1], f[2]]})
    return {'ref': t.get('ref'), 'name': t.get('name'), 'par': par, 'hc': num(t.get('handicap')),
            'm': m, 'msrc': msrc, 'tee': [tee[0], tee[1]], 'green': [round(green[0], 6), round(green[1], 6)],
            'greenSrc': 'osm:green' if green != end else 'osm:hole-end', 'bend': bend, 'hz': hz, 'straight': round(total), 'line': [[round(p[0], 6), round(p[1], 6)] for p in g],
            'course': t.get('golf:course') or t.get('course')}

# ---------- 공략 문구 생성 ----------
CLUBS = [['드라이버', 200], ['3번우드', 180], ['5번우드', 165], ['유틸', 155], ['5번 아이언', 145], ['6번 아이언', 135],
         ['7번 아이언', 125], ['8번 아이언', 115], ['9번 아이언', 105], ['피칭', 95], ['어프로치 웨지', 80], ['샌드 웨지', 65]]

def club_for(d):
    for n, v in reversed(CLUBS):
        if v >= d - 4: return n
    return '드라이버'

def ro(w):
    """'으로/로' 조사"""
    ch = w[-1]
    if '가' <= ch <= '힣':
        jong = (ord(ch) - 0xAC00) % 28
        return w + ('로' if jong in (0, 8) else '으로')
    return w + '로'

def pick(seed, arr):
    i = int(hashlib.md5(seed.encode()).hexdigest(), 16) % len(arr)
    return arr[i]

SIDE = {'L': '왼쪽', 'R': '오른쪽'}
ORD = ['앞', '왼쪽', '오른쪽', '뒤']

def gen_strategy(f, seed):
    par, m, hc = f['par'], f['m'], f.get('hc')
    if not par:
        return None
    hz = f['hz']; bend = f['bend']; geo = f.get('geo', True)
    water = [z for z in hz if 'water' in z['k']]
    ob = [z for z in hz if z['k'] == 'out_of_bounds']
    tot = f['straight'] or (m or 0)
    near_green = [z for z in hz if tot and z['fwd'] > tot - 45]
    gb = [z for z in near_green if z['k'] == 'bunker']
    gw = [z for z in near_green if 'water' in z['k']]

    def side_of(z):
        return '오른쪽' if z['lat'] > 8 else '왼쪽' if z['lat'] < -8 else '정면'

    def gside(z):
        if z['fwd'] < tot - 12 and abs(z['lat']) < 14: return '앞'
        if z['fwd'] > tot + 12 and abs(z['lat']) < 14: return '뒤'
        return '오른쪽' if z['lat'] > 0 else '왼쪽'

    plan, tips = [], []
    sh = 'S'
    if par == 3:
        sh = 'P'
        if m:
            c = club_for(m)
            title = '거리가 긴 파3' if m >= 175 else '짧은 파3' if m <= 125 else pick(seed + 't', ['정확도가 먼저인 파3', '클럽 선택이 관건인 파3', '한 번에 올리는 숏홀'])
            plan.append(f'{m}m, {c} 거리로 그린 중앙')
        else:
            title = '파3 숏홀'
            plan.append('핀보다 그린 중앙을 겨냥')
        if gw:
            plan.append(f'그린 {gside(gw[0])} 물, 짧지 않게')
            tips.append(f'그린 {gside(gw[0])}에 물이 있어요. 짧으면 바로 벌타라 한 클럽 넉넉하게 잡는 편이 안전해요.')
        if gb:
            sides = sorted(set(gside(z) for z in gb), key=ORD.index)
            plan.append(f'그린 {"·".join(sides)} 벙커 피하기')
            tips.append(f'그린 {"·".join(sides)}에 벙커가 있어요. 핀이 벙커 쪽이면 욕심내지 말고 그린 가운데로 보내세요.')
        if m and m >= 175:
            tips.append('주말골퍼에겐 원온이 쉽지 않은 거리예요. 그린 앞에 떨어뜨리고 어프로치로 파를 노려도 충분해요.')
        elif m and m <= 125:
            tips.append('짧은 홀이라 핀을 직접 노리고 싶지만, 그린 중앙에 올리는 것만으로 보기를 막을 수 있어요.')
        tips.append(pick(seed + 'p3', ['티잉 구역에서 바람을 꼭 확인하세요. 앞바람이면 한 클럽 더 잡아요.',
                                       '원온만 하면 투퍼트 파가 기본이니 거리를 맞추는 데 집중하세요.',
                                       '스윙은 평소보다 부드럽게, 클럽은 넉넉하게 잡는 게 파3의 기본이에요.']))
    else:
        long_name = '롱홀' if par >= 5 else '미들홀'
        if bend:
            sh = bend['side']
            title = f'{SIDE[bend["side"]]}으로 꺾인 도그레그 {long_name}'
        elif m and par == 4 and m >= 370:
            title = '길게 뻗은 미들홀'
        elif m and par == 4 and m <= 300:
            title = '짧은 미들홀'
        elif geo:
            title = '곧게 뻗은 ' + long_name
        else:
            title = ('긴 ' if m and ((par == 4 and m >= 370) or (par >= 5 and m >= 480)) else '') + long_name
        land = [z for z in hz if 150 <= z['fwd'] <= 250]
        lw = [z for z in land if 'water' in z['k']]
        lb = [z for z in land if z['k'] == 'bunker']
        tee_club = '드라이버'
        if bend and par == 4 and bend.get('at') and 60 < bend['at'] < 190:
            tee_club = '우드나 유틸'
            plan.append(f'꺾이는 곳이 티에서 약 {bend["at"]}m, {ro(tee_club)} 코너 앞까지')
        elif lw:
            z = lw[0]
            if abs(z['lat']) < 15 and z['fwd'] < 220:
                tee_club = '우드나 유틸'
                plan.append(f'티에서 {z["fwd"]}m 부근 해저드, {ro(tee_club)} 앞에 끊기')
            else:
                opp = {'왼쪽': '오른쪽', '오른쪽': '왼쪽', '정면': '해저드 앞'}[side_of(z)]
                plan.append(f'티샷 낙하지점 {side_of(z)} 해저드, {opp} 페어웨이로')
        elif lb:
            s = collections.Counter(side_of(z) for z in lb).most_common(1)[0][0]
            opp = {'왼쪽': '오른쪽', '오른쪽': '왼쪽', '정면': '벙커 앞'}[s]
            plan.append(f'티샷 낙하지점 {s} 벙커, {opp} 페어웨이를 겨냥')
        elif bend:
            plan.append(f'티샷은 페어웨이 {SIDE["R" if bend["side"] == "L" else "L"]} 쪽, 코너를 무리하게 넘기지 않기')
        elif m and par == 4 and m <= 300:
            tee_club = '우드나 유틸'
            plan.append('드라이버 대신 우드나 유틸로 페어웨이 지키기')
        else:
            plan.append('드라이버로 페어웨이 가운데' if geo else '드라이버로 페어웨이 지키기')
        if ob:
            s = collections.Counter(side_of(z) for z in ob).most_common(1)[0][0]
            plan.append(f'{s} OB 주의')
        drive = 200 if tee_club == '드라이버' else 175
        if m:
            rem = m - drive
            if par == 4:
                if rem <= 165:
                    r = max(rem, 50)
                    plan.append(f'세컨은 약 {r}m, {ro(club_for(r))} 온그린')
                else:
                    plan.append(f'세컨이 {rem}m 넘게 남으면 그린 앞에 끊고 어프로치')
                if m >= 370:
                    tips.append(f'{m}m로 긴 편이라 무리한 투온보다 세 번에 올리는 보기 작전이 큰 실수를 줄여 줘요.')
                elif m <= 300:
                    tips.append(f'{m}m로 짧아요. 정확한 티샷 뒤 짧은 웨지로 붙이면 버디 기회예요.')
            else:
                rem2 = rem - 165
                if rem2 <= 40:
                    plan.append('세컨을 우드로 잘 보내면 그린 근처, 짧은 어프로치')
                else:
                    plan.append('세컨은 끊어 가서 세 번째 샷을 100m 안팎으로')
                tips.append(f'{m}m 파5예요. 투온 욕심보다 세 번째 샷을 자신 있는 거리에 남기는 게 파에 가까워요.' if m >= 450 else
                            f'{m}m로 짧은 파5예요. 티샷이 잘 맞으면 투온도 노려볼 만하지만, 쓰리온 파도 충분해요.')
        mid_w = [z for z in water if 60 < z['fwd'] < tot - 45]
        if mid_w and not lw:
            z = mid_w[0]
            tips.append(f'티에서 약 {z["fwd"]}m 지점 {side_of(z)}에 물이 있어요. 그쪽으로 휘는 샷을 조심하세요.')
        if bend:
            tips.append(pick(seed + 'b', [f'{SIDE[bend["side"]]}으로 휘는 홀이라 티샷 방향이 세컨 거리를 좌우해요.',
                                         '코너를 질러가면 거리는 줄지만 실패하면 숲이나 러프예요. 안전한 쪽 페어웨이가 먼저예요.']))
        if gb or gw:
            parts = []
            if gw: parts.append(f'{gside(gw[0])} 물')
            if gb:
                sides = sorted(set(gside(z) for z in gb), key=ORD.index)
                parts.append(f'{"·".join(sides)} 벙커')
            plan.append('그린 ' + ', '.join(parts) + ' 확인 후 어프로치')
            if len(tips) < 2:
                tips.append(f'그린 주변 {", ".join(parts)}가 있어요. 핀이 그쪽이면 그린 가운데를 노리는 게 안전해요.')
    if hc:
        if hc <= 4:
            tips.append(f'핸디캡 {hc}번, 코스에서 어려운 홀이에요. 보기도 좋은 스코어라고 생각하고 침착하게.')
        elif hc >= 15:
            tips.append(f'핸디캡 {hc}번으로 비교적 쉬운 홀이에요. 파 이상을 노려볼 기회예요.')
    if len(tips) < 2:
        tips.append(pick(seed + 'g', ['티샷만 페어웨이에 두면 무난하게 풀리는 홀이에요.',
                                      '특별한 함정이 많지 않은 홀이에요. 리듬을 지키며 파를 노려 보세요.',
                                      '세컨샷 거리를 미리 계산해 두면 클럽 선택이 쉬워져요.'] if geo else
                         ['티잉 구역에서 벙커·해저드 위치를 먼저 확인하고 안전한 쪽을 고르세요.',
                          '세컨샷 남은 거리를 미리 계산해 두면 클럽 선택이 쉬워져요.',
                          '무리한 공략보다 다음 샷이 편한 자리를 고르는 게 스코어를 지켜 줘요.']))
    return {'t': title, 'sh': sh, 'plan': plan[:3], 'tips': tips[:3], 'src': 'generated'}

# ---------- manual (웹에서 확인한 사실: par / 핸디캡 / 거리) ----------
manual = []
for p in sorted(glob.glob(os.path.join(KR, 'data', 'manual', '*.json'))):
    d = json.load(open(p, encoding='utf-8'))
    d['file'] = os.path.basename(p)
    manual.append(d)

# 수동 자료 ↔ OSM 골프장 연결: 이름에 match 가 들어 있는 후보 중 (더 긴 match, 홀 많은 곳, 넓은 곳) 우선
MAN_OF = {}
_taken = set()
for d in sorted(manual, key=lambda d: -len(d['match'])):
    if d.get('osm'):
        MAN_OF[d['osm']] = d; _taken.add(d['osm']); continue
    cands = [c for c in courses if c['id'] not in _taken and d['match'] in clean_name(c['tags']).replace(' ', '')]
    if not cands: continue
    best = max(cands, key=lambda c: (len(holes_by.get(c['id'], [])), c['area'] or 0))
    MAN_OF[best['id']] = d; _taken.add(best['id'])

def find_manual(cid):
    return MAN_OF.get(cid)

def region_of(c):
    r = raw.get('regions', {}).get(c['id'], {})
    sido = SIDO_FIX.get(r.get('4', ''), r.get('4', '')) or sido_guess(*c['c'])
    sgg = r.get('6', '')
    t = c['tags']
    if not sido and t.get('addr:province'): sido = SIDO_FIX.get(t['addr:province'], t['addr:province'])
    if not sgg and t.get('addr:city'): sgg = t['addr:city']
    return sido, sgg

def site_url(u):  # 홈페이지 주소: http(s) 만
    u = (u or '').strip().split(';')[0].strip()
    if u and '://' not in u: u = 'http://' + u
    return u if re.match(r'https?://[^\s"\'<>]+$', u) else None

def hole_rec(no, f=None, par=None, m=None, hc=None, msrc=None, yd=None):
    h = {'no': no, 'par': par, 'm': m, 'mSrc': msrc, 'hc': hc}
    if yd: h['yd'] = yd
    if f:
        h.update({'name': f['name'], 'green': f['green'], 'greenSrc': f['greenSrc'], 'tee': f['tee'], 'line': f['line'],
                  'dogleg': f['bend']['side'] if f['bend'] else None, 'hazards': f['hz']})
        if h['par'] is None: h['par'] = f['par']
        if h['m'] is None and f['m']: h['m'] = f['m']; h['mSrc'] = f['msrc']
        if h['hc'] is None and f['hc']: h['hc'] = int(f['hc'])
    sf = {'geo': f is not None, 'par': h['par'], 'm': h['m'], 'hc': h['hc'], 'hz': (f or {}).get('hz', []), 'bend': (f or {}).get('bend'),
          'straight': (f or {}).get('straight') or h['m']}
    h['strategy'] = gen_strategy(sf, str(no) + str(h['m']) + str(h['par']))
    return h

def split_loops(facts):
    """golf:course 태그로 묶고, 같은 번호가 겹치면 '앞 홀 그린 → 다음 홀 티' 가까운 순으로 이어 9/18홀 코스를 나눈다."""
    tagged = collections.OrderedDict()
    for f in facts: tagged.setdefault(f['course'] or '', []).append(f)
    out = collections.OrderedDict()
    for tname, fl in tagged.items():
        refs = collections.Counter(num(f['ref']) for f in fl)
        if not fl or max(refs.values()) <= 1:
            out[tname] = sorted(fl, key=lambda f: num(f['ref']) or 999); continue
        pool = [f for f in fl if num(f['ref'])]
        chains = []
        while pool:
            start = min(pool, key=lambda f: num(f['ref']))
            ch = [start]; pool.remove(start)
            while True:
                nr = num(ch[-1]['ref']) + 1
                nx = [f for f in pool if num(f['ref']) == nr and dist(ch[-1]['green'], f['tee']) < 600]
                if not nx: break
                b = min(nx, key=lambda f: dist(ch[-1]['green'], f['tee']))
                ch.append(b); pool.remove(b)
            chains.append(ch)
        chains.sort(key=lambda c: (num(c[0]['ref']), -len(c)))
        for i, ch in enumerate(chains):
            pref = os.path.commonprefix([f['name'] or '' for f in ch]).strip(' -0123456789')
            nm = (tname + ' ' if tname else '') + (pref or f'코스 {chr(65 + i)}')
            while nm in out: nm += "'"
            out[nm] = ch
        for f in fl:
            if not num(f['ref']): out.setdefault('기타', []).append(f)
    return out

os.makedirs(os.path.join(KR, 'courses'), exist_ok=True)
for old in glob.glob(os.path.join(KR, 'courses', '*.json')): os.remove(old)
index = []
used_manual = set()
for c in courses:
    t = c['tags']
    name = clean_name(t)
    hs = holes_by.get(c['id'], [])
    if not name and not hs: continue
    if c['small'] and not hs: continue  # 연습장 크기의 작은 윤곽
    man = find_manual(c['id'])
    if man: used_manual.add(man['file']); name = man.get('name') or name
    if not name: name = '(이름 없는 골프장)'
    sido, sgg = region_of(c)
    facts = [hole_facts(h) for h in hs]
    # OSM 홀을 코스(golf:course 태그) 별로 묶고 번호 순 정렬
    groups = split_loops(facts)
    subs = []
    if man:
        mc = man['courses']
        # OSM 그룹이 하나이고 번호가 겹치지 않으면, 수동 코스 중 길이가 맞는 것과 연결
        osm_single = len(groups) == 1 and len({num(f['ref']) for f in facts}) == len(facts)
        for cname, rows in mc.items():
            fmap = {}
            if osm_single and len(mc) == 1:
                fmap = {int(num(f['ref'])): f for f in facts if num(f['ref'])}
            hl = [hole_rec(i + 1, fmap.get(i + 1), par=r[0], hc=r[1] if r[1] else None,
                           m=(None if not r[2] else r[2] if man.get('unit') == 'm' else round(r[2] * 0.9144)), msrc=('web' if r[2] else None), yd=(None if man.get('unit') == 'm' or not r[2] else r[2])) for i, r in enumerate(rows)]
            subs.append({'name': cname, 'tee': man.get('tee'), 'holes': hl})
    else:
        for gname, fl in groups.items():
            hl = [hole_rec(int(num(f['ref'])) if num(f['ref']) else None, f) for f in fl]
            subs.append({'name': gname, 'holes': hl})
    def full(sc):
        return len(sc['holes']) >= 9 and all(h['par'] and h['m'] for h in sc['holes'])
    complete = any(full(sc) for sc in subs)
    nh = sum(len(sc['holes']) for sc in subs)
    tag_holes = num(t.get('holes') or t.get('golf:holes'))
    slug = slugify(c)
    rec = {'slug': slug, 'osm': c['id'], 'name': name, 'nameEn': t.get('name:en'), 'sido': sido, 'sgg': sgg,
           'lat': c['c'][0], 'lon': c['c'][1],
           'holes': int(tag_holes) if tag_holes else (man or {}).get('holesTotal') or (nh if nh >= 9 else None),
           'mapped': nh, 'complete': complete, 'web': bool(man),
           'website': site_url((man or {}).get('website') or t.get('website') or t.get('contact:website')),
           'par': any(len(sc['holes']) >= 9 and all(h['par'] for h in sc['holes']) for sc in subs)}  # 파만 있어도 라운드 가능
    index.append(rec)
    if subs:
        out = dict(rec)
        out['courses'] = subs
        out['bb'] = c.get('bb')
        out['sources'] = ['© OpenStreetMap contributors (ODbL)'] + ((man or {}).get('sources') or [])
        out['note'] = '공략(strategy)은 파·거리·도그레그·벙커/해저드 위치 같은 사실 정보만으로 자동 작성한 것이며 골프장 공식 공략이 아닙니다.'
        json.dump(out, open(os.path.join(KR, 'courses', slug + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

for d in manual:
    if d['file'] in used_manual: continue
    print('manual only (OSM 윤곽 없음):', d['file'])
    slug = 'web-' + d['file'][:-5]
    subs = [{'name': cname, 'tee': d.get('tee'), 'holes': [hole_rec(i + 1, None, par=r[0], hc=r[1] or None,
             m=(None if not r[2] else r[2] if d.get('unit') == 'm' else round(r[2] * 0.9144)), msrc=('web' if r[2] else None), yd=(None if d.get('unit') == 'm' or not r[2] else r[2]))
             for i, r in enumerate(rows)]} for cname, rows in d['courses'].items()]
    nh = sum(len(x['holes']) for x in subs)
    rec = {'slug': slug, 'osm': None, 'name': d['name'], 'nameEn': None, 'sido': d.get('sido', ''), 'sgg': d.get('sgg', ''),
           'lat': d.get('lat'), 'lon': d.get('lon'), 'holes': d.get('holesTotal') or nh, 'mapped': nh, 'complete': True, 'web': True,
           'website': site_url(d.get('website')), 'par': True}
    index.append(rec)
    out = dict(rec); out['courses'] = subs; out['sources'] = d.get('sources', [])
    out['note'] = '공략(strategy)은 파·거리 같은 사실 정보만으로 자동 작성한 것이며 골프장 공식 공략이 아닙니다.'
    json.dump(out, open(os.path.join(KR, 'courses', slug + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
# ---------- manual_geo (위성 사진으로 직접 확인한 티·그린 좌표) ----------
# kr/data/manual_geo/<slug>.json: {"slug","src":"satellite-manual","courses":{"코스 번호":{"홀 번호":{"tee":[lat,lon],"green":[lat,lon]}}},"notes"}
# 코스 JSON 에 tee/green 이 없을 때만 채운다(teeSrc/greenSrc = "sat-manual"). 거리 검사에 안 맞으면 넣지 않는다.
def geo_ok(h, tee, green):
    if not h.get('m') or not h.get('par'): return False
    r = dist(tee, green) / h['m']
    # 티는 뒤 티(백 티)일 수 있어 스코어카드(레귤러)보다 조금 길 수 있음
    return 0.85 <= r <= 1.20 if h['par'] == 3 else 0.6 <= r <= 1.10
for p in sorted(glob.glob(os.path.join(KR, 'data', 'manual_geo', '*.json'))):
    mg = json.load(open(p, encoding='utf-8'))
    cp = os.path.join(KR, 'courses', mg['slug'] + '.json')
    if not os.path.exists(cp): print('manual_geo: 골프장 없음', mg['slug']); continue
    cd = json.load(open(cp, encoding='utf-8'))
    n = 0
    for ci, hm in mg['courses'].items():
        if int(ci) >= len(cd['courses']): continue
        for h in cd['courses'][int(ci)]['holes']:
            g = hm.get(str(h['no']))
            if not g: continue
            tee, green = g.get('tee'), g.get('green')
            if h.get('tee') and h.get('green'): continue
            t2 = h.get('tee') or tee; g2 = h.get('green') or green
            if not (t2 and g2) or not geo_ok(h, t2, g2):
                print('manual_geo 거리 안 맞음, 건너뜀:', mg['slug'], ci, h['no']); continue
            if not h.get('tee'): h['tee'] = [round(tee[0], 6), round(tee[1], 6)]; h['teeSrc'] = 'sat-manual'
            if not h.get('green'): h['green'] = [round(green[0], 6), round(green[1], 6)]; h['greenSrc'] = 'sat-manual'
            n += 1
    if n:
        cd['sources'] = (cd.get('sources') or []) + ['티·그린 위치 일부: 위성 사진(Esri World Imagery)에서 직접 확인']
        json.dump(cd, open(cp, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    print('manual_geo', mg['slug'], n, '홀')

SORD = ['서울', '경기', '인천', '강원', '충북', '충남', '대전', '세종', '경북', '대구', '경남', '부산', '울산', '전북', '전남', '광주', '제주', '']
index.sort(key=lambda r: (not r['complete'], SORD.index(r['sido']) if r['sido'] in SORD else 99, r['name']))
json.dump({'generated': raw['generated'], 'count': len(index),
           'license': '© OpenStreetMap contributors (ODbL); 일부 홀 정보는 공개 스코어카드로 확인',
           'courses': index}, open(os.path.join(KR, 'courses.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('courses', len(index), 'with holes', sum(1 for r in index if r['mapped']), 'complete', sum(1 for r in index if r['complete']))
