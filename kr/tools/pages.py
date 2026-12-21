#!/usr/bin/env python3
# 골프장 소개 페이지(검색 유입용) 만들기: kr/courses.json + kr/courses/*.json → cc/<slug>.html, cc/index.html, cc/sitemap.xml
# kr/tools/build.py 다음에 실행. 앱(index.html)은 건드리지 않는다. 모든 문장은 숫자로 만든다(다른 사이트 문구 복사 없음).
# 거리가 있는 골프장만 검색에 노출(index), 파만 있는 곳은 noindex — 거리가 채워지면 저절로 바뀐다.
import json, os, glob, math, datetime
from html import escape
from urllib.parse import urlparse, quote
KR = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ROOT = os.path.dirname(KR); OUT = os.path.join(ROOT, 'cc')
BASE = 'https://jleemedia01.github.io/golf/'
SITES = {'hole19golf.com': 'Hole19', 'golfpass.com': 'GolfPass', '18birdies.com': '18Birdies', 'golfingrecord.com': 'golfingrecord'}
rj = lambda p: json.load(open(p, encoding='utf-8'))
e = lambda s: escape(str(s if s is not None else ''), quote=True)
host = lambda u: urlparse(u).netloc.lower().removeprefix('www.')
def km(a, b):
    k = math.cos(math.radians(a['lat'])) * 111.32
    return math.hypot((a['lat'] - b['lat']) * 110.57, (a['lon'] - b['lon']) * k)
def checked(osm):  # 확인한 날 (워커 결과의 시각)
    ts = 0
    for d in ('results', 'dist'):
        p = os.path.join(KR, 'worker', d, f'{osm}.json')
        if osm and os.path.exists(p):
            r = rj(p)
            if r.get('status') == 'ok': ts = max(ts, r.get('ts') or 0)
    return datetime.datetime.fromtimestamp(ts, datetime.timezone(datetime.timedelta(hours=9))).strftime('%Y-%m-%d') if ts else None

CSS = ''':root{--g:#1f5a43;--g2:#e8f1ec;--o:#b9531a;--ink:#17231c;--mute:#5d6c63;--line:#e3e8e5;--bg:#f6f7f5;--card:#fff}
@media(prefers-color-scheme:dark){:root{--g:#8fd0b2;--g2:#20352b;--o:#f0a070;--ink:#e8eeea;--mute:#a3b1a9;--line:#2c3a33;--bg:#121a16;--card:#1a2520}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 -apple-system,"Apple SD Gothic Neo","Noto Sans KR",sans-serif;word-break:keep-all;overflow-wrap:anywhere}
main{max-width:760px;margin:0 auto;padding:16px}a{color:var(--g)}nav{font-size:14px;color:var(--mute)}h1{font-size:26px;line-height:1.3;margin:12px 0 6px}h2{font-size:19px;margin:30px 0 8px}
.m{color:var(--mute);font-size:14px}.b{display:inline-block;background:var(--g2);color:var(--g);border-radius:99px;padding:3px 11px;font-size:13px;font-weight:700;margin:4px 6px 4px 0}.b.w{color:var(--o)}
.go{display:block;text-align:center;background:#1f5a43;color:#fff;text-decoration:none;font-weight:700;border-radius:12px;padding:14px;margin:16px 0 8px}
.t{overflow-x:auto;background:var(--card);border:1px solid var(--line);border-radius:12px}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}th,td{padding:9px 10px;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}th{font-size:13px;color:var(--mute)}td:last-child.p,th.p{text-align:left;white-space:normal;min-width:210px}tr:last-child td{border:0;font-weight:700}
ul.l{list-style:none;padding:0;margin:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:2px 16px}ul.l li{padding:6px 0;border-bottom:1px solid var(--line)}
footer{margin:36px 0 20px;padding-top:14px;border-top:1px solid var(--line);font-size:13px;color:var(--mute)}'''

def shell(title, desc, url, body, index=True, ld=None):
    lds = f'<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False).replace("<", chr(92) + "u003c")}</script>\n' if ld else ''
    return f'''<!doctype html>
<html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(desc)}">
<meta name="robots" content="{'index,follow' if index else 'noindex,follow'}"><link rel="canonical" href="{e(url)}">
<meta property="og:type" content="website"><meta property="og:site_name" content="골프콩"><meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}"><meta property="og:url" content="{e(url)}"><meta property="og:image" content="{BASE}icon-512.png">
<link rel="icon" href="../icon-180.png"><link rel="stylesheet" href="style.css">
{lds}</head><body><main>
{body}
</main></body></html>
'''

def summary(c):  # 숫자로만 만드는 코스 요약
    H = c['holes']; out = [f"파{sum(h['par'] for h in H)}", f'{len(H)}홀', '파3 {}개 · 파4 {}개 · 파5 {}개'.format(*[sum(h['par'] == p for h in H) for p in (3, 4, 5)])]
    full = all(h.get('m') for h in H)
    if full: out.append(f"전장 {sum(h['m'] for h in H):,}m")
    s = ' · '.join(out) + '.'
    if full:
        a = max(H, key=lambda h: h['m']); p3 = [h for h in H if h['par'] == 3]
        s += f" 가장 긴 홀은 {a['no']}번(파{a['par']}, {a['m']}m)"
        if p3: b = min(p3, key=lambda h: h['m']); s += f", 가장 짧은 파3은 {b['no']}번({b['m']}m)"
        s += '입니다.'
    hc = [h for h in H if h.get('hc')]
    if len(hc) == len(H): x = min(hc, key=lambda h: h['hc']); s += f" 핸디캡 번호로 보면 {x['no']}번 홀(파{x['par']})이 가장 어렵습니다."
    return s

def table(c):
    H = c['holes']; hc = any(h.get('hc') for h in H); m = any(h.get('m') for h in H)
    rows = ''
    for h in H:
        plan = ' · '.join((h.get('strategy') or {}).get('plan') or []) if h.get('m') or h.get('hazards') else ''
        rows += f"<tr><td>{h['no']}</td><td>{h['par']}</td>" + (f"<td>{str(h['m']) + 'm' if h.get('m') else '–'}</td>" if m else '') + (f"<td>{h.get('hc') or '–'}</td>" if hc else '') + (f'<td class="p">{e(plan)}</td>' if m else '') + '</tr>'
    tot = f"<tr><td>계</td><td>{sum(h['par'] for h in H)}</td>" + (f"<td>{format(sum(h['m'] for h in H), ',') + 'm' if all(h.get('m') for h in H) else '–'}</td>" if m else '') + ('<td></td>' if hc else '') + ('<td class="p"></td>' if m else '') + '</tr>'
    return '<div class="t"><table><thead><tr><th>홀</th><th>파</th>' + ('<th>거리</th>' if m else '') + ('<th>핸디캡</th>' if hc else '') + ('<th class="p">공략</th>' if m else '') + f'</tr></thead><tbody>{rows}{tot}</tbody></table></div>'

def main():
    os.makedirs(OUT, exist_ok=True)
    for f in glob.glob(os.path.join(OUT, '*.html')): os.remove(f)
    L = [c for c in rj(os.path.join(KR, 'courses.json'))['courses'] if c.get('par') and not c['name'].startswith('(')]
    dup = {n for n in (c['name'] for c in L) if sum(x['name'] == n for x in L) > 1}
    urls = []
    for c in L:
        d = rj(os.path.join(KR, 'courses', c['slug'] + '.json'))
        cs = [x for x in d['courses'] if len(x['holes']) >= 9 and all(h['par'] for h in x['holes'])]
        nh = sum(len(x['holes']) for x in cs); allm = all(h.get('m') for x in cs for h in x['holes']); anym = any(all(h.get('m') for h in x['holes']) for x in cs)
        place = ' '.join(x for x in (c['sido'], c['sgg']) if x); nm = c['name'] + (f" ({c['sgg']})" if c['name'] in dup else '')
        names = [x['name'] for x in cs if x['name']]; url = f"{BASE}cc/{quote(c['slug'])}.html"
        what = '홀별 파·거리·공략' if anym else '홀별 파'
        title = f"{nm} {what} | {place} {nh}홀 - 골프콩"
        desc = f"{place} {c['name']} {nh}홀" + (f"({', '.join(names)} 코스)" if len(names) > 1 else '') + f"의 {'홀별 파, 거리, 핸디캡과 공략' if anym else '홀별 파'}을 표로 정리했습니다. 라운드 스코어카드로 바로 쓸 수 있습니다."
        src = [s for s in d.get('sources', []) if s.startswith('http')]; hs = [host(s) for s in src]
        site = c.get('website'); official = bool(site) and host(site) in hs
        badge = f'<span class="b">{"공식 홈페이지 자료 포함" if official else "공개 스코어카드 기준" if src else "지도 자료(OpenStreetMap) 기준"}</span>'
        badge += '' if allm else f'<span class="b w">{"일부 코스 거리 미확인" if anym else "거리 미확인"}</span>'
        if c.get('holes') and c['holes'] > nh: badge += f'<span class="b w">전체 {c["holes"]}홀 중 {nh}홀 정보</span>'
        when = checked(c.get('osm'))
        near = sorted(((km(c, x), x) for x in L if x is not c and c.get('lat') and x.get('lat')), key=lambda t: t[0])[:6]
        app = '../index.html#cc=' + quote(c['slug'])
        b = f'<nav><a href="../index.html">골프콩</a> › <a href="index.html">전국 골프장</a> › {e(c["sido"])}</nav>\n<h1>{e(nm)} {what}</h1>\n<p class="m">{e(place)} · {nh}홀' + (f" · {e(', '.join(names))}" if len(names) > 1 else '') + f'</p>\n<p>{badge}</p>\n<a class="go" href="{e(app)}">⛳ 이 골프장으로 스코어 기록하기</a>\n'
        q = 'https://search.naver.com/search.naver?query=' + quote(f"{c['name']} {c['sgg'] or ''} 골프장 홈페이지")
        b += '<p>' + (f'<a href="{e(site)}" target="_blank" rel="noopener">골프장 홈페이지 ↗</a> · ' if site else '') + f'<a href="{e(q)}" target="_blank" rel="noopener nofollow">네이버에서 찾기 ↗</a></p>\n'
        for x in cs:
            b += f"<h2>{e((x['name'] + ' 코스') if x['name'] and '코스' not in x['name'] else x['name'] or '코스')}</h2>\n<p>{e(summary(x))}</p>\n"
            if any(h.get('m') for h in x['holes']) and x.get('tee') and '미확인' not in x['tee']: b += f"<p class=\"m\">거리 기준 티: {e(x['tee'].replace(' · yd→m 환산', ' (야드를 미터로 환산)'))}</p>\n"
            b += table(x) + '\n'
        if near: b += '<h2>가까운 골프장</h2>\n<ul class="l">' + ''.join(f'<li><a href="{e(quote(x["slug"]))}.html">{e(x["name"])}</a> <span class="m">{k:.0f}km</span></li>' for k, x in near) + '</ul>\n'
        cr = [f'<a href="{e(s)}" rel="noopener nofollow">{e(SITES.get(host(s)) or ("공식 홈페이지" if site and host(s) == host(site) else host(s)))}</a>' for s in dict.fromkeys(src)]
        b += '<footer>' + (f'확인한 날 {when} · ' if when else '') + '출처: ' + ', '.join(cr + ['<a href="https://www.openstreetmap.org/copyright" rel="noopener">© OpenStreetMap contributors (ODbL)</a>']) + '<br>공략은 파·거리 같은 숫자로 골프콩이 자동 작성한 것으로 골프장의 공식 공략이 아닙니다. 코스 사정에 따라 실제와 다를 수 있으니 현장 안내를 우선해 주세요.</footer>'
        ld = [{'@context': 'https://schema.org', '@type': 'GolfCourse', 'name': c['name'], 'url': url, **({'sameAs': site} if site else {}), 'address': {'@type': 'PostalAddress', 'addressCountry': 'KR', 'addressRegion': c['sido'], 'addressLocality': c['sgg']}, **({'geo': {'@type': 'GeoCoordinates', 'latitude': c['lat'], 'longitude': c['lon']}} if c.get('lat') else {})},
              {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [{'@type': 'ListItem', 'position': 1, 'name': '전국 골프장', 'item': BASE + 'cc/index.html'}, {'@type': 'ListItem', 'position': 2, 'name': c['name'], 'item': url}]}]
        open(os.path.join(OUT, c['slug'] + '.html'), 'w', encoding='utf-8').write(shell(title, desc, url, b, anym, ld))
        c['_m'] = anym
        if anym: urls.append((url, when))
    reg = {}
    for c in L: reg.setdefault(c['sido'] or '기타', []).append(c)
    b = f'<nav><a href="../index.html">골프콩</a></nav>\n<h1>전국 골프장 홀별 파·거리</h1>\n<p>{len(L)}곳의 홀별 파를 볼 수 있고, 이 가운데 {len(urls)}곳은 거리와 공략까지 있습니다.</p>\n<p>' + ' · '.join(f'<a href="#r{i}">{e(r)} {len(v)}</a>' for i, (r, v) in enumerate(reg.items())) + '</p>\n'
    for i, (r, v) in enumerate(reg.items()):
        b += f'<h2 id="r{i}">{e(r)}</h2>\n<ul class="l">' + ''.join(f'<li><a href="{e(quote(c["slug"]))}.html">{e(c["name"])}</a> <span class="m">{e(c["sgg"])}{"" if c["_m"] else " · 파만"}</span></li>' for c in sorted(v, key=lambda c: c['name'])) + '</ul>\n'
    b += '<footer>골프장 위치: <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors (ODbL)</a></footer>'
    open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8').write(shell('전국 골프장 홀별 파·거리·공략 모음 - 골프콩', f'전국 골프장 {len(L)}곳의 홀별 파와 거리, 공략을 지역별로 찾아보세요.', BASE + 'cc/index.html', b))
    open(os.path.join(OUT, 'style.css'), 'w', encoding='utf-8').write(CSS)
    open(os.path.join(OUT, 'sitemap.xml'), 'w', encoding='utf-8').write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + ''.join(f'<url><loc>{e(u)}</loc>' + (f'<lastmod>{w}</lastmod>' if w else '') + '</url>\n' for u, w in [(BASE + 'cc/index.html', None)] + sorted(urls)) + '</urlset>\n')
    print('pages', len(L), 'index', len(urls))
main()
