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
            '전라남도': '전남', '경상북도': '경북', '경상남도': '경남', '제주특별자치도': '제주'}
# 시도 대략 경계 (지역 질의가 실패했을 때만 쓰는 근사)
def sido_guess(lat, lon):
    if lat < 33.7: return '제주'
    return ''

EXCL = re.compile(r'연습장|드라이빙|레인지|range|스크린|골프존|인도어|실내|퍼팅|미니|파크골프|park ?golf|게이트볼|시뮬|연습', re.I)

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
    if not c.get('c'): continue
    bb = c.get('bb')
    area = 0
    if bb:
        area = dist((bb[0], bb[1]), (bb[2], bb[1])) * dist((bb[0], bb[1]), (bb[0], bb[3])) / 1e6
    c['area'] = area
    if area and area < 0.05 and not name:
        continue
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
        m = round(L / 5) * 5; msrc = 'osm:geometry'  # 도면 선 길이(근사)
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
        hz.append({'k': kind, 'fwd': round(fw), 'lat': round(lt)})
    return {'ref': t.get('ref'), 'name': t.get('name'), 'par': par, 'hc': num(t.get('handicap')),
            'm': m, 'msrc': msrc, 'tee': [tee[0], tee[1]], 'green': [round(green[0], 6), round(green[1], 6)],
            'greenSrc': 'osm:green' if green != end else 'osm:hole-end', 'bend': bend, 'hz': hz, 'straight': round(total),
            'course': t.get('golf:course') or t.get('course')}

# ---------- 공략 문구 생성 ----------
CLUBS = [['드라이버', 200], ['3번우드', 180], ['5번우드', 165], ['유틸', 155], ['5번 아이언', 145], ['6번 아이언', 135],
         ['7번 아이언', 125], ['8번 아이언', 115], ['9번 아이언', 105], ['피칭', 95], ['어프로치 웨지', 80], ['샌드 웨지', 65]]

def club_for(d):
    for n, v in reversed(CLUBS):
        if v >= d - 4: return n
    return '드라이버'

def pick(seed, arr):
    i = int(hashlib.md5(seed.encode()).hexdigest(), 16) % len(arr)
    return arr[i]

SIDE = {'L': '왼쪽', 'R': '오른쪽'}

def gen_strategy(f, seed):
    par, m = f['par'], f['m']
    if not par:
        return None
    hz = f['hz']; bend = f['bend']
    water = [z for z in hz if 'water' in z['k']]
    bunk = [z for z in hz if z['k'] == 'bunker']
    ob = [z for z in hz if z['k'] == 'out_of_bounds']
    tot = f['straight'] or (m or 0)
    near_green = [z for z in hz if z['fwd'] > tot - 45]
    gb = [z for z in near_green if z['k'] == 'bunker']
    gw = [z for z in near_green if 'water' in z['k']]

    def side_of(z):
        return '오른쪽' if z['lat'] > 8 else '왼쪽' if z['lat'] < -8 else '정면'

    def gside(z):
        if z['fwd'] < tot - 12 and abs(z['lat']) < 14: return '앞'
        if z['fwd'] > tot + 12 and abs(z['lat']) < 14: return '뒤'
        return '오른쪽' if z['lat'] > 0 else '왼쪽'

    plan, tips = [], []
    title = ''
    sh = 'S'
    if par == 3:
        sh = 'P'
        if m:
            c = club_for(m)
            title = pick(seed + 't', ['정확도가 먼저인 파3', '한 번에 올리는 숏홀', '클럽 선택이 관건인 파3']) if m < 170 else '거리가 긴 파3'
            plan.append(f'{m}m, {c} 기준으로 그린 중앙')
        else:
            title = '파3 숏홀'
            plan.append('그린 중앙을 겨냥')
        if gw:
            plan.append(f'그린 {gside(gw[0])} 물, 넉넉한 클럽으로')
            tips.append(f'그린 {gside(gw[0])}에 물이 있어요. 짧으면 바로 벌타라 한 클럽 길게 잡는 편이 안전해요.')
        if gb:
            sides = sorted(set(gside(z) for z in gb), key=['앞', '왼쪽', '오른쪽', '뒤'].index)
            plan.append(f'그린 {"·".join(sides)} 벙커 피하기')
            tips.append(f'그린 {"·".join(sides)}에 벙커가 있어요. 핀이 벙커 쪽에 꽂혀 있으면 그린 가운데로 보내세요.')
        if m and m >= 170:
            tips.append('주말골퍼에겐 원온이 쉽지 않은 거리예요. 그린 앞에 떨어뜨려 어프로치로 파를 노려도 충분해요.')
        elif m and m <= 130:
            tips.append('짧은 홀이라 욕심이 나지만, 핀보다 그린 중앙이 보기를 막아 줘요.')
        if not tips:
            tips.append(pick(seed + 'p3', ['바람 방향을 확인하고 클럽을 고르세요. 앞바람이면 한 클럽 더.',
                                           '티샷만 그린에 올리면 투퍼트 파가 기본이에요.']))
    else:
        if bend:
            sh = bend['side']
            title = f'{SIDE[bend["side"]]}으로 꺾인 도그레그'
        else:
            title = '곧게 뻗은 ' + ('롱홀' if par == 5 else '미들홀')
        # 티샷
        land = [z for z in hz if 150 <= z['fwd'] <= 250]
        lw = [z for z in land if 'water' in z['k']]
        lb = [z for z in land if z['k'] == 'bunker']
        tee_club = '드라이버'
        if bend and par == 4 and bend['at'] and bend['at'] < 200:
            tee_club = '우드나 유틸'
            plan.append(f'꺾이는 곳이 티에서 약 {bend["at"]}m, {tee_club}로 코너 앞까지')
        elif lw:
            z = lw[0]
            if abs(z['lat']) < 15 and z['fwd'] - 20 < 200:
                tee_club = '우드나 유틸'
                plan.append(f'티샷 {z["fwd"]}m 부근 해저드, {tee_club}로 앞에 끊기')
            else:
                plan.append(f'티샷 낙하지점 {side_of(z)} 해저드, 반대쪽 페어웨이로')
        elif lb:
            s = collections.Counter(side_of(z) for z in lb).most_common(1)[0][0]
            opp = {'왼쪽': '오른쪽', '오른쪽': '왼쪽', '정면': '벙커 앞'}[s]
            plan.append(f'티샷 낙하지점 {s} 벙커, {opp} 페어웨이를 겨냥')
        else:
            plan.append('드라이버로 페어웨이 가운데' if not bend else f'티샷은 페어웨이 {SIDE["R" if bend["side"]=="L" else "L"]} 쪽, 코너를 무리하게 넘기지 않기')
        if ob:
            s = collections.Counter(side_of(z) for z in ob).most_common(1)[0][0]
            plan.append(f'{s} OB 주의')
        # 두 번째 샷
        drive = 200 if tee_club == '드라이버' else 175
        if m:
            rem = m - drive
            if par == 4:
                if rem <= 165:
                    plan.append(f'세컨은 약 {max(rem, 60)}m, {club_for(max(rem, 60))}로 온그린')
                else:
                    plan.append(f'세컨이 {rem}m 이상 남으면 그린 앞에 끊고 어프로치')
                if m >= 380:
                    title = title if bend else '길게 뻗은 미들홀'
                    tips.append(f'{m}m로 긴 편이라 투온보다 쓰리온 보기를 기본으로 잡으면 큰 실수가 줄어요.')
                elif m <= 320:
                    tips.append(f'{m}m로 짧은 편이에요. 드라이버 대신 정확한 클럽으로 티샷하고 짧은 웨지로 붙여 보세요.')
            else:
                rem2 = rem - 165
                if rem2 > 0:
                    plan.append(f'세컨은 우드로 {rem2 if rem2<130 else 100}m 안쪽을 남기기')
                tips.append(f'{m}m 파5예요. 투온보다는 세 번째 샷을 좋아하는 거리에 남기는 게 버디·파에 가까워요.' if m >= 430 else
                            f'{m}m로 짧은 파5예요. 티샷이 잘 맞으면 투온도 노려볼 만해요.')
        # 해저드 설명
        mid_w = [z for z in water if 60 < z['fwd'] < tot - 45]
        if mid_w and not lw:
            z = mid_w[0]
            tips.append(f'티에서 약 {z["fwd"]}m 지점 {side_of(z)}에 물이 있어요. 그 방향으로 휘는 샷을 조심하세요.')
        if bend and not any('도그레그' in x for x in tips):
            tips.append(pick(seed + 'b', [f'{SIDE[bend["side"]]}으로 휘는 홀이라 티샷 방향이 세컨 거리를 좌우해요.',
                                         f'코너를 질러가면 거리가 줄지만, 실패하면 숲이나 러프예요. 안전한 쪽 페어웨이가 먼저예요.']))
        if gb or gw:
            parts = []
            if gw: parts.append(f'{gside(gw[0])} 물')
            if gb:
                sides = sorted(set(gside(z) for z in gb), key=['앞', '왼쪽', '오른쪽', '뒤'].index)
                parts.append(f'{"·".join(sides)} 벙커')
            plan.append('그린 ' + ', '.join(parts) + ' 확인 후 어프로치')
        if not tips:
            tips.append(pick(seed + 'g', ['티샷만 페어웨이에 두면 무난하게 풀리는 홀이에요.',
                                          '특별한 함정은 적은 홀이에요. 리듬을 지키며 파를 노려 보세요.']))
    plan = plan[:3]
    tips = tips[:3]
    return {'t': title, 'sh': sh, 'plan': plan, 'tips': tips, 'src': 'generated'}

# ---------- manual (웹에서 확인한 사실: par / 핸디캡 / 거리) ----------
manual = []
for p in sorted(glob.glob(os.path.join(KR, 'data', 'manual', '*.json'))):
    d = json.load(open(p, encoding='utf-8'))
    d['file'] = os.path.basename(p)
    manual.append(d)

def find_manual(name):
    n = name.replace(' ', '')
    for d in manual:
        if d.get('osm') and False: pass
        if d['match'] in n: return d
    return None

def region_of(c):
    r = raw.get('regions', {}).get(c['id'], {})
    sido = SIDO_FIX.get(r.get('4', ''), r.get('4', '')) or sido_guess(*c['c'])
    sgg = r.get('6', '')
    t = c['tags']
    if not sido and t.get('addr:province'): sido = SIDO_FIX.get(t['addr:province'], t['addr:province'])
    if not sgg and t.get('addr:city'): sgg = t['addr:city']
    return sido, sgg

def hole_rec(no, f=None, par=None, m=None, hc=None, msrc=None, yd=None):
    h = {'no': no, 'par': par, 'm': m, 'mSrc': msrc, 'hc': hc}
    if yd: h['yd'] = yd
    if f:
        h.update({'name': f['name'], 'green': f['green'], 'greenSrc': f['greenSrc'], 'tee': f['tee'],
                  'dogleg': f['bend']['side'] if f['bend'] else None, 'hazards': f['hz']})
        if h['par'] is None: h['par'] = f['par']
        if h['m'] is None and f['m']: h['m'] = f['m']; h['mSrc'] = f['msrc']
        if h['hc'] is None and f['hc']: h['hc'] = int(f['hc'])
    sf = {'par': h['par'], 'm': h['m'], 'hz': (f or {}).get('hz', []), 'bend': (f or {}).get('bend'),
          'straight': (f or {}).get('straight') or h['m']}
    h['strategy'] = gen_strategy(sf, str(no) + str(h['m']) + str(h['par']))
    return h

os.makedirs(os.path.join(KR, 'courses'), exist_ok=True)
for old in glob.glob(os.path.join(KR, 'courses', '*.json')): os.remove(old)
index = []
used_manual = set()
for c in courses:
    t = c['tags']
    name = clean_name(t)
    hs = holes_by.get(c['id'], [])
    if not name and not hs: continue
    man = find_manual(name) if name else None
    if man and man['file'] in used_manual and not hs: man = None
    if man: used_manual.add(man['file']); name = man.get('name') or name
    if not name: name = '(이름 없는 골프장)'
    sido, sgg = region_of(c)
    facts = [hole_facts(h) for h in hs]
    # OSM 홀을 코스(golf:course 태그) 별로 묶고 번호 순 정렬
    groups = collections.OrderedDict()
    for f in sorted(facts, key=lambda f: (f['course'] or '', num(f['ref']) or 999)):
        groups.setdefault(f['course'] or '', []).append(f)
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
                           m=(r[2] if man.get('unit') == 'm' else round(r[2] * 0.9144)), msrc='web', yd=(None if man.get('unit') == 'm' else r[2])) for i, r in enumerate(rows)]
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
           'website': t.get('website') or t.get('contact:website') or None}
    index.append(rec)
    if subs:
        out = dict(rec)
        out['courses'] = subs
        out['sources'] = ['© OpenStreetMap contributors (ODbL)'] + ((man or {}).get('sources') or [])
        out['note'] = '공략(strategy)은 파·거리·도그레그·벙커/해저드 위치 같은 사실 정보만으로 자동 작성한 것이며 골프장 공식 공략이 아닙니다.'
        json.dump(out, open(os.path.join(KR, 'courses', slug + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

missing = [d['file'] for d in manual if d['file'] not in used_manual]
if missing: print('manual not matched:', missing)
SORD = ['서울', '경기', '인천', '강원', '충북', '충남', '대전', '세종', '경북', '대구', '경남', '부산', '울산', '전북', '전남', '광주', '제주', '']
index.sort(key=lambda r: (not r['complete'], SORD.index(r['sido']) if r['sido'] in SORD else 99, r['name']))
json.dump({'generated': raw['generated'], 'count': len(index),
           'license': '© OpenStreetMap contributors (ODbL); 일부 홀 정보는 공개 스코어카드로 확인',
           'courses': index}, open(os.path.join(KR, 'courses.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print('courses', len(index), 'with holes', sum(1 for r in index if r['mapped']), 'complete', sum(1 for r in index if r['complete']))
