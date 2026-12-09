"""ntfy 'golfkong-map' 주제에 사용자들이 보낸 티·그린 위치를 모아 kr/data/crowd.json 을 만든다.
ntfy는 메시지를 약 12시간만 보관하므로 1시간마다 실행해 kr/data/crowd_raw.jsonl 에 쌓는다."""
import json,os,math,statistics,urllib.request
R='kr/data/crowd_raw.jsonl';O='kr/data/crowd.json'
seen=set();rows=[]
if os.path.exists(R):
  for l in open(R,encoding='utf-8'):
    try:o=json.loads(l);rows.append(o);seen.add(o['mid'])
    except Exception:pass
new=0
try:
  raw=urllib.request.urlopen(urllib.request.Request('https://ntfy.sh/golfkong-map/json?poll=1&since=14h',headers={'User-Agent':'golfkong-crowd'}),timeout=60).read().decode()
  for l in raw.splitlines():
    try:m=json.loads(l)
    except Exception:continue
    if m.get('event')!='message' or m['id'] in seen:continue
    try:o=json.loads(m['message'])
    except Exception:continue
    if not isinstance(o,dict) or o.get('k') not in('g','t') or not isinstance(o.get('p'),list) or len(o['p'])!=2:continue
    rows.append({'mid':m['id'],'time':m['time'],'id':str(o.get('id',''))[:80],'k':o['k'],'p':[float(o['p'][0]),float(o['p'][1])],'a':int(o.get('a') or 0)});seen.add(m['id']);new+=1
except Exception as e:print('fetch fail',e)
with open(R,'w',encoding='utf-8') as f:
  for o in rows:f.write(json.dumps(o,ensure_ascii=False)+'\n')
def hav(a,b):
  R0=6371000;p1,p2=math.radians(a[0]),math.radians(b[0]);dp=p2-p1;dl=math.radians(b[1]-a[1])
  return 2*R0*math.asin(math.sqrt(math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2))
cache={}
def course(slug):
  if slug not in cache:
    try:cache[slug]=json.load(open(f'kr/courses/{slug}.json',encoding='utf-8'))
    except Exception:cache[slug]=None
  return cache[slug]
G={}
for o in rows:
  slug,_,rest=o['id'].partition('/')
  c=course(slug)
  if not c or not c.get('lat'):continue
  if hav([c['lat'],c['lon']],o['p'])>3000:continue        # 골프장에서 3km 밖이면 버림
  if o['a']>25:continue                                    # GPS 정확도 나쁜 값 버림 (-1 = 지도 탭)
  G.setdefault(o['id'],{}).setdefault(o['k'],[]).append(o['p'])
out={}
for hid,d in G.items():
  e={}
  for k,ps in d.items():
    med=[statistics.median(p[0] for p in ps),statistics.median(p[1] for p in ps)]
    near=[p for p in ps if hav(p,med)<25]                  # 중앙값에서 25m 안의 값만 다시 평균
    if not near:continue
    e[k]=[round(statistics.median(p[0] for p in near),6),round(statistics.median(p[1] for p in near),6)];e['n'+k]=len(near)
  if 'g' in e and 't' in e:
    d=hav(e['g'],e['t'])
    if d<60 or d>650:e.pop('t');e.pop('nt',None)            # 티-그린 거리가 말이 안 되면 티는 빼기
  if e:out[hid]=e
json.dump(out,open(O,'w',encoding='utf-8'),ensure_ascii=False,separators=(',',':'))
print('new',new,'rows',len(rows),'holes',len(out))
