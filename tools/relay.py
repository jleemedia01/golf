import json,urllib.request,io,base64,urllib.parse,sys
from PIL import Image
room=sys.argv[1];T='https://ntfy.sh/occ-golf-'+room
raw=urllib.request.urlopen(T+'/json?poll=1&since=all').read().decode().splitlines()
C={};done=set()
for l in raw:
  m=json.loads(l);
  try:o=json.loads(m.get('message',''))
  except Exception:continue
  if o.get('op')=='chr':C.setdefault(o['id'],{'t':o['t'],'p':{}})['p'][o['n']]=o['d']
for i,c in C.items():
  print(i,'chunks',len(c['p']),'/',c['t'])
  if len(c['p'])!=c['t']:print('  incomplete');continue
  u=json.loads(''.join(c['p'][k] for k in range(c['t'])))
  sh=Image.new('RGBA',(320,320))
  for j,n in enumerate(['wow','happy','ok','sad']):
    d=u['m'].get(n)
    if not d:continue
    im=Image.open(io.BytesIO(base64.b64decode(d.split(',',1)[1]))).convert('RGBA').resize((160,160))
    sh.paste(im,((j%2)*160,(j//2)*160))
  b=io.BytesIO();sh.save(b,'PNG')
  meta=json.dumps({'op':'chra','id':i,'k':urllib.parse.quote(u.get('k','캐릭터')),'by':'relay'})
  r=urllib.request.Request(T+'?filename=chr-'+i+'.png&message='+urllib.parse.quote(meta),data=b.getvalue(),method='POST')
  print('  posted',urllib.request.urlopen(r).status)
