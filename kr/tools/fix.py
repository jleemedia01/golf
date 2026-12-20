"""앱의 '이 홀 파·거리가 틀려요' 제보(ntfy 'golfkong-fix')를 kr/data/fix_raw.jsonl 에 쌓고
kr/data/fix.json 에 홀별로 묶는다. ntfy는 약 12시간만 보관하므로 crowd.yml 이 매시간 같이 돌린다.
제보는 사실 확인 전 자료다. 바로 반영하지 않고, 같은 값을 여러 사람이 보냈는지 보고 사람이 manual 에 옮긴다."""
import json,os,urllib.request,collections
R='kr/data/fix_raw.jsonl';O='kr/data/fix.json'
seen=set();rows=[]
if os.path.exists(R):
  for l in open(R,encoding='utf-8'):
    try:o=json.loads(l);rows.append(o);seen.add(o['mid'])
    except Exception:pass
new=0
try:
  raw=urllib.request.urlopen(urllib.request.Request('https://ntfy.sh/golfkong-fix/json?poll=1&since=14h',headers={'User-Agent':'golfkong-fix'}),timeout=60).read().decode()
  for l in raw.splitlines():
    try:m=json.loads(l)
    except Exception:continue
    if m.get('event')!='message' or m['id'] in seen:continue
    try:o=json.loads(m['message'])
    except Exception:continue
    if not isinstance(o,dict) or not isinstance(o.get('id'),str) or o['id'].count('/')!=2:continue
    try:par=int(o.get('par') or 0);dist=int(o.get('m') or 0);hc=int(o.get('hc') or 0)
    except Exception:continue
    if par not in(3,4,5,6) or not(dist==0 or 40<=dist<=700) or not(0<=hc<=18):continue
    cur=o.get('cur') if isinstance(o.get('cur'),dict) else {}
    rows.append({'mid':m['id'],'time':m['time'],'id':o['id'][:100],'name':str(o.get('name',''))[:60],'hole':int(o.get('hole') or 0),
      'par':par,'m':dist,'hc':hc,'memo':str(o.get('memo',''))[:80],'cur':{k:int(cur.get(k) or 0) for k in('par','m','hc')},'by':str(o.get('by',''))[:20]})
    seen.add(m['id']);new+=1
except Exception as e:print('fetch fail',e)
with open(R,'w',encoding='utf-8') as f:
  for o in rows:f.write(json.dumps(o,ensure_ascii=False)+'\n')
# 홀별 묶음: 같은 사람(by)은 마지막 제보 하나만 센다
G=collections.defaultdict(dict)
for o in sorted(rows,key=lambda r:r['time']):G[o['id']][o['by'] or o['mid']]=o
out={}
for hid,by in G.items():
  L=list(by.values());vote=lambda k:collections.Counter(x[k] for x in L if x[k]).most_common()
  out[hid]={'name':L[-1]['name'],'hole':L[-1]['hole'],'n':len(L),'cur':L[-1]['cur'],'par':vote('par'),'m':vote('m'),'hc':vote('hc'),
    'memo':[x['memo'] for x in L if x['memo']][-5:],'last':max(x['time'] for x in L)}
json.dump(out,open(O,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('new',new,'rows',len(rows),'holes',len(out))
