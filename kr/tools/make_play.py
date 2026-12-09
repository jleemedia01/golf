# 메인 앱(index.html)을 복사해 전국 골프장용 kr/play.html 을 만든다. 메인 앱 파일은 읽기만 한다.
# 메인 앱이 바뀌면 다시 실행: python3 kr/tools/make_play.py
import os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MAIN = '--main' in sys.argv  # 메인 앱(index.html)에 직접 통합
s = open(os.path.join(ROOT, 'index.html'), encoding='utf-8').read()
if 'const OCC_H=H' in s: sys.exit('이미 통합된 index.html 입니다')

def rep(old, new, count=1, page_only=False):
    if page_only and MAIN: return
    global s
    n = s.count(old)
    if n != count:
        sys.exit(f'바꿀 곳을 못 찾음 ({n}/{count}): {old[:70]}')
    s = s.replace(old, new)

# ---- 머리말 ----
rep('<title>올림픽CC 라운드 기록</title><link rel="manifest" href="manifest.json"><link rel="apple-touch-icon" href="icon-180.png">',
    '<title>골프 라운드 기록</title><link rel="apple-touch-icon" href="../icon-180.png">', page_only=True)
rep('<meta name="apple-mobile-web-app-title" content="올림픽CC">', '<meta name="apple-mobile-web-app-title" content="골프 라운드">', page_only=True)
if not MAIN: s = re.sub(r'<meta name="claude:search" content="[^"]*">',
           '<meta name="claude:search" content="전국 골프장을 골라 라운딩하며 쓰는 모바일 골프 스코어카드 앱. 올림픽CC 앱의 기능(스코어·리액션·공략·GPS 그린 거리·클럽 추천)을 다른 골프장에 쓸 수 있게 한 판.">', s, count=1)
rep('<h1>올림픽CC 라운드</h1>', '<h1 id="cname">올림픽CC 라운드</h1>')

# ---- 코스 데이터: H 를 바꿀 수 있게 ----
rep('const H=[', 'let H=[')
rep('\nconst CH=[', "\nconst OCC_H=H;let CN='올림픽CC';const isOCC=()=>H===OCC_H;const NH=()=>H.length;\nconst CH=[")
rep("const KEY='occ-round-v1',HKEY='occ-hist-v1';", "const KEY='kr-round-v1',HKEY='kr-hist-v1';", page_only=True)
rep('holesN:9,cur:0', 'holesN:NH(),cur:0')
rep('const hole=i=>H[i%9];', 'const hole=i=>H[i%H.length];')
rep('<img class="hmap" src="${MAPS[i%9]}" alt="${i%9+1}번 홀 코스맵">',
    '${isOCC()?`<img class="hmap" src="${MAPS[i%9]}" alt="${i%9+1}번 홀 코스맵">`:holeMapHTML(i)}')
rep('<span>핸디캡 ${h.hc}</span>', "${h.hc&&h.hc!=='-'?`<span>핸디캡 ${h.hc}</span>`:''}")
# 홀별 저장(그린 위치·핀)은 코스 홀 수 기준
s = s.replace('S.cur%9===6', '(isOCC()&&S.cur%9===6)')
n = s.count('S.cur%9')
s = s.replace('S.cur%9', 'S.cur%NH()')
s = s.replace('(isOCC()&&S.cur%NH()===6)', '(isOCC()&&S.cur%9===6)')
print('S.cur%9 →', n)
# 올림픽CC 전용 음성(홀 공략 낭독, 홀별 멘트)은 올림픽CC에서만
rep("'g_'+(i%9+1)]", "isOCC()?'g_'+(i%9+1):null]")
rep('const ex=[],hn=i%9+1;', 'const ex=[],hn=isOCC()?i%9+1:0;')
# 홀 수 선택
rep("${[9,18].map(n=>`<button data-hn=\"${n}\" class=\"${S.holesN===n?'on':''}\">${n===9?'9홀':'18홀 (2바퀴)'}</button>`).join('')}",
    "${(NH()>=18?[NH(),9]:[NH(),NH()*2]).map(n=>`<button data-hn=\"${n}\" class=\"${S.holesN===n?'on':''}\">${n===NH()?n+'홀':n>NH()?n+'홀 (2바퀴)':'전반 9홀만'}</button>`).join('')}")
rep('<div class="card"><h3 style="font-size:20px;margin-bottom:8px">라운드 설정</h3>',
    '<div class="card"><h3 style="font-size:20px;margin-bottom:8px">라운드 설정</h3><div class="lab">골프장</div><button class="btn ghost" data-pick="1" style="width:100%;margin-bottom:10px">⛳ ${esc(CN)} · 골프장 바꾸기</button>')
# 렌더 때마다 저장된 코스와 맞추기
rep('function render(){renderTop();', 'function render(){syncCourse();renderTop();')
rep('S.greens=gr;draft={};', 'S.greens=gr;S.cdef=cd;S.greensBy=gb;draft={};')
rep('const keep=S.players,hn=S.holesN,snd=S.sound,gr=S.greens,cu=S.custom;', 'const keep=S.players,hn=S.holesN,snd=S.sound,gr=S.greens,cu=S.custom,cd=S.cdef,gb=S.greensBy;')
# 공유 문구
rep('`올림픽CC 라운드 결과\\n`', '`${CN} 라운드 결과\\n`')
rep("title:'올림픽CC 같이 기록해요',text:'올림픽CC 스코어 같이 기록해요! ", "title:CN+' 같이 기록해요',text:CN+' 스코어 같이 기록해요! ")
rep("writeText('올림픽CC 같이 기록해요! '+u)", "writeText(CN+' 같이 기록해요! '+u)")
# 방(같이 기록하기): 메인 앱과 섞이지 않게 + 골프장 전달
rep("const TOP=c=>'https://ntfy.sh/occ-golf-'+c;", "const TOP=c=>'https://ntfy.sh/krgolf-'+c;", page_only=True)
rep("if(create){pub({op:'holes',n:S.holesN});", "if(create){if(S.cdef)pub({op:'course',c:S.cdef.key});pub({op:'holes',n:S.holesN});")
rep("else if(o.op==='holes'){S.holesN=o.n;if(S.cur>=S.holesN)S.cur=0}",
    "else if(o.op==='course'){if(!S.cdef||S.cdef.key!==o.c)setCourse(o.c,true)}else if(o.op==='holes'){S.holesN=o.n;if(S.cur>=S.holesN)S.cur=0}")
# 클라우드 저장은 메인 앱과 다른 문서에
if not MAIN: s = s.replace(".doc('current')", ".doc('kr-current')").replace(".doc('history')", ".doc('kr-history')")
# 음성 파일은 상위 폴더(audio/)
rep("return p.replace(/[^/]*$/,'')})();", "return p.replace(/[^/]*$/,'')+'../'})();", page_only=True)

PICK_ALL = open(os.path.join(ROOT, 'kr', 'tools', 'play_picker.js'), encoding='utf-8').read()
PICK, BOOT = PICK_ALL.split('//--BOOT--')
rep("const NH=()=>H.length;\n", "const NH=()=>H.length;\n" + PICK + "\n")
CSS = '''<style>
.hsvg{background:none;max-width:200px;margin:12px auto 0}.hmapl{height:300px;margin-top:12px;border-radius:12px;overflow:hidden;background:#cfe5c2;z-index:0}.hsvg svg{width:100%;height:auto;display:block}
#pick{position:fixed;inset:0;z-index:90;background:var(--bg);overflow:auto;padding:0 0 40px}
#pick .ph{background:var(--g);color:#fff;padding:16px 0 14px;position:sticky;top:0;z-index:1}
#pick .ph h2{font-size:26px}#pick .ph p{margin:2px 0 0;font-size:13px;opacity:.85}
#pick .x{float:right;background:rgba(255,255,255,.16);border:0;color:#fff;border-radius:12px;min-height:40px;padding:0 14px}
#pick .pr{display:flex;align-items:center;gap:10px;width:100%;text-align:left;background:var(--card);border:0;border-radius:14px;padding:12px 14px;margin:7px 0;box-shadow:0 1px 0 var(--line)}
#pick .pr b{font-size:16px}#pick .pr small{display:block;color:var(--mute);font-size:13px}
#pick .pr.on{outline:3px solid var(--o)}
#pick .sub{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 14px}
#pick .sub button{min-height:42px;border:1.5px solid var(--line);background:var(--card);border-radius:999px;padding:0 14px;color:var(--ink)}
#pick .note{font-size:12px;color:var(--mute);margin:12px 2px}
</style>'''
rep('</head>', CSS + '\n</head>')
rep('\nrender();\n}\n</script>', '\nrender();\n' + BOOT + '\n}\n</script>')
out = os.path.join(ROOT, 'index.html') if MAIN else os.path.join(ROOT, 'kr', 'play.html')
open(out, 'w', encoding='utf-8').write(s)
print('saved', out, len(s))
