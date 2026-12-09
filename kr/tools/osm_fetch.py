# 한국 골프장·홀 데이터를 OpenStreetMap(Overpass)에서 받아 kr/data/osm_raw.json 으로 저장한다.
# GitHub Actions(.github/workflows/kr-osm.yml)에서 실행. 데이터 © OpenStreetMap contributors (ODbL)
import json, urllib.request, urllib.parse, time, os, sys

EPS = ['https://overpass-api.de/api/interpreter',
       'https://overpass.kumi.systems/api/interpreter',
       'https://overpass.private.coffee/api/interpreter']

def q(query, timeout=300, eps=None):
    last = None
    for attempt in range(1):
        for url in (eps or EPS):
            try:
                req = urllib.request.Request(url, data=urllib.parse.urlencode({'data': query}).encode(),
                                             headers={'User-Agent': 'jleemedia01-golf-kr/1.0'})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return json.load(r)
            except Exception as e:
                last = e
                print('fail', url, e, file=sys.stderr)
                time.sleep(10)
    raise last

A = 'area["ISO3166-1"="KR"][admin_level=2]->.a;'

def r6(x): return round(x, 6)

def save():
    os.makedirs('kr/data', exist_ok=True)
    with open('kr/data/osm_raw.json', 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, separators=(',', ':'))


out = {'generated': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'license': 'ODbL, © OpenStreetMap contributors'}

# 1) 골프장 (윤곽 bbox + 중심)
d = q('[out:json][timeout:300];' + A + '(way["leisure"="golf_course"](area.a);relation["leisure"="golf_course"](area.a););out tags center bb;')
out['courses'] = [{'id': e['type'][0] + str(e['id']), 'tags': e.get('tags', {}),
                   'c': [r6(e['center']['lat']), r6(e['center']['lon'])] if 'center' in e else None,
                   'bb': [r6(e['bounds']['minlat']), r6(e['bounds']['minlon']), r6(e['bounds']['maxlat']), r6(e['bounds']['maxlon'])] if 'bounds' in e else None}
                  for e in d['elements']]
print('courses', len(out['courses']), flush=True)
save()

# 2) 홀 (티→그린 선)
d = q('[out:json][timeout:300];' + A + 'way["golf"="hole"](area.a);out tags geom;')
out['holes'] = [{'id': e['id'], 'tags': e.get('tags', {}), 'g': [[r6(p['lat']), r6(p['lon'])] for p in e.get('geometry', [])]}
                for e in d['elements']]
print('holes', len(out['holes']), flush=True)
save()

# 3) 그린·티·벙커·해저드·OB 중심점
d = q('[out:json][timeout:300];' + A + '(way["golf"~"^(green|tee|bunker|water_hazard|lateral_water_hazard|out_of_bounds|fairway)$"](area.a);'
      'relation["golf"~"^(green|water_hazard|lateral_water_hazard)$"](area.a););out tags center;')
feats = []
for e in d['elements']:
    if 'center' not in e: continue
    feats.append([e['tags'].get('golf'), r6(e['center']['lat']), r6(e['center']['lon'])])
out['features'] = feats
print('features', len(feats), flush=True)
save()

# 4) 시도·시군구 소속 (영역별로 골프장 id 나열)
try:
    d = q('[out:json][timeout:600];' + A + 'rel(area.a)["boundary"="administrative"]["admin_level"~"^(4|6)$"];map_to_area->.regs;'
          'foreach.regs->.r((way["leisure"="golf_course"](area.r);relation["leisure"="golf_course"](area.r);)->.g;'
          '.r out tags;.g out ids;);', timeout=600, eps=EPS[:1])
    reg = {}
    cur = None
    for e in d['elements']:
        if e['type'] == 'area':
            t = e.get('tags', {})
            cur = (t.get('admin_level'), t.get('name:ko') or t.get('name'))
        elif cur:
            reg.setdefault(e['type'][0] + str(e['id']), {})[cur[0]] = cur[1]
    out['regions'] = reg
    print('regions', len(reg))
except Exception as e:
    print('region query failed', e)
    out['regions'] = {}

os.makedirs('kr/data', exist_ok=True)
with open('kr/data/osm_raw.json', 'w', encoding='utf-8') as f:
    json.dump(out, f, ensure_ascii=False, separators=(',', ':'))
print('saved', os.path.getsize('kr/data/osm_raw.json'))
