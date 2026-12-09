import json,urllib.request,urllib.parse,collections
Q='''[out:json][timeout:180];area["ISO3166-1"="KR"][admin_level=2]->.a;
(way["leisure"="golf_course"](area.a);relation["leisure"="golf_course"](area.a););out tags center;
way["golf"="hole"](area.a);out tags center;way["golf"="green"](area.a);out ids center;'''
for url in ['https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter']:
  try:
    r=urllib.request.urlopen(urllib.request.Request(url,data=urllib.parse.urlencode({'data':Q}).encode(),headers={'User-Agent':'golf-check'}),timeout=200);d=json.load(r);break
  except Exception as e:print('fail',url,e)
E=d['elements'];C=[e for e in E if e.get('tags',{}).get('leisure')=='golf_course'];H=[e for e in E if e.get('tags',{}).get('golf')=='hole'];G=[e for e in E if 'tags' not in e or e.get('tags',{}).get('golf')=='green']
print('courses',len(C),'named',sum(1 for c in C if 'name' in c['tags']));print('holes',len(H),'with par',sum(1 for h in H if 'par' in h['tags']));print('greens',len(G))
# assign holes to nearest course center
import math
cc=[(c['center']['lat'],c['center']['lon'],c['tags'].get('name','?')) for c in C if 'center' in c]
cnt=collections.Counter()
for h in H:
  la,lo=h['center']['lat'],h['center']['lon'];best=min(cc,key=lambda c:(c[0]-la)**2+(c[1]-lo)**2);cnt[best[2]]+=1
full=[(n,k) for n,k in cnt.items() if k>=9];print('courses with >=9 holes mapped',len(full),'>=18',sum(1 for n,k in full if k>=18))
for n,k in sorted(full,key=lambda x:-x[1])[:15]:print(' ',n,k)
print('olympic?',[ (n,k) for n,k in cnt.items() if '올림픽' in n])
