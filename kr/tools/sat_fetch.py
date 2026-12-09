# 홀 위치(티·그린) 수작업 확인용 자료 받기 — GitHub Actions(.github/workflows/kr-sat.yml)에서 실행.
# kr/tools/sat_targets.json 의 골프장마다
#   1) Overpass 로 그 범위의 golf=* (green/tee/fairway/bunker/hole/water) 도형 전체
#   2) Esri World Imagery 타일을 이어 붙인 위성 사진 (작업용, main 에는 넣지 않음)
# 을 받아 out/ 에 저장한다. 워크플로가 out/ 을 작업 브랜치(kr-sat-work)에 올린다.
# 위성 사진은 좌표를 눈으로 읽기 위한 작업 자료일 뿐 앱·저장소 main 에는 들어가지 않는다.
import json, math, os, sys, time, urllib.request, urllib.parse, io
from PIL import Image

OUT = 'out'
EPS = ['https://overpass-api.de/api/interpreter', 'https://overpass.kumi.systems/api/interpreter',
       'https://overpass.private.coffee/api/interpreter']
UA = {'User-Agent': 'jleemedia01-golf-kr/1.0 (hole map check)'}
TILE = 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'


def overpass(query, timeout=180):
    last = None
    for url in EPS:
        try:
            req = urllib.request.Request(url, data=urllib.parse.urlencode({'data': query}).encode(), headers=UA)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except Exception as e:
            last = e; print('overpass fail', url, e, file=sys.stderr); time.sleep(5)
    raise last


def osm_api(s, w, n, e):
    """Overpass 가 안 될 때: OSM API map 호출로 같은 모양(elements: way + tags + geometry) 만들기"""
    import xml.etree.ElementTree as ET
    url = f'https://api.openstreetmap.org/api/0.6/map?bbox={w},{s},{e},{n}'
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        root = ET.fromstring(r.read())
    nodes = {nd.get('id'): (float(nd.get('lat')), float(nd.get('lon'))) for nd in root.iter('node')}
    els = []
    for wy in root.iter('way'):
        tags = {t.get('k'): t.get('v') for t in wy.findall('tag')}
        if not ('golf' in tags or tags.get('leisure') == 'golf_course' or tags.get('natural') == 'water'): continue
        geom = [{'lat': nodes[nd.get('ref')][0], 'lon': nodes[nd.get('ref')][1]} for nd in wy.findall('nd') if nd.get('ref') in nodes]
        els.append({'type': 'way', 'id': int(wy.get('id')), 'tags': tags, 'geometry': geom})
    return {'elements': els}


def tx(lon, z): return (lon + 180) / 360 * 2 ** z
def ty(lat, z):
    r = math.radians(lat)
    return (1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * 2 ** z


def get_tile(z, x, y):
    for i in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(TILE.format(z=z, x=x, y=y), headers=UA), timeout=30) as r:
                return Image.open(io.BytesIO(r.read())).convert('RGB')
        except Exception as e:
            print('tile fail', z, x, y, e, file=sys.stderr); time.sleep(2)
    return Image.new('RGB', (256, 256), (0, 0, 0))


def mosaic(name, bb, z):
    s, w, n, e = bb
    x0, x1 = int(tx(w, z)), int(tx(e, z))
    y0, y1 = int(ty(n, z)), int(ty(s, z))
    nx, ny = x1 - x0 + 1, y1 - y0 + 1
    print(name, 'tiles', nx * ny, flush=True)
    if nx * ny > 900: print('too many tiles, skip'); return
    img = Image.new('RGB', (nx * 256, ny * 256))
    from concurrent.futures import ThreadPoolExecutor
    jobs = [(xx, yy) for yy in range(y0, y1 + 1) for xx in range(x0, x1 + 1)]
    with ThreadPoolExecutor(8) as ex:
        for (xx, yy), im in zip(jobs, ex.map(lambda j: get_tile(z, j[0], j[1]), jobs)):
            img.paste(im, ((xx - x0) * 256, (yy - y0) * 256))
    img.save(os.path.join(OUT, name + f'.z{z}.jpg'), quality=88)
    return {'z': z, 'x0': x0, 'y0': y0, 'w': nx * 256, 'h': ny * 256}


def main():
    os.makedirs(OUT, exist_ok=True)
    cfg = json.load(open('kr/tools/sat_targets.json', encoding='utf-8'))
    meta = {}
    # 이름으로 골프장 찾기 (OSM 윤곽과 연결 안 된 곳)
    if cfg.get('names'):
        rx = '|'.join(cfg['names'])
        d = overpass('[out:json][timeout:120];area["ISO3166-1"="KR"][admin_level=2]->.a;'
                     f'(nwr["leisure"="golf_course"]["name"~"{rx}"](area.a););out tags center bb;')
        json.dump(d, open(os.path.join(OUT, 'name_search.json'), 'w'), ensure_ascii=False)
    for t in cfg['targets']:
        s, w, n, e = t['bb']
        try:
            d = overpass(f'[out:json][timeout:120];(way["golf"]({s},{w},{n},{e});relation["golf"]({s},{w},{n},{e});'
                         f'way["leisure"="golf_course"]({s},{w},{n},{e});way["natural"="water"]({s},{w},{n},{e}););out tags geom;')
            json.dump(d, open(os.path.join(OUT, t['slug'] + '.osm.json'), 'w'), ensure_ascii=False)
        except Exception as ex:
            print('osm fail', t['slug'], ex)
            try:
                json.dump(osm_api(s, w, n, e), open(os.path.join(OUT, t['slug'] + '.osm.json'), 'w'), ensure_ascii=False)
                print('osm api ok', t['slug'])
            except Exception as ex2:
                print('osm api fail', t['slug'], ex2)
        m = mosaic(t['slug'], t['bb'], t.get('z', 18)) if t.get('img', True) else None
        if m: meta[t['slug']] = m
        time.sleep(1)
    json.dump(meta, open(os.path.join(OUT, 'meta.json'), 'w'), indent=1)


main()
