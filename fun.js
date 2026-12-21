// 골프콩 재미 기능: 홀 미션 · 이모지 던지기 · 시상식(오늘의 칭호) · 도장깨기(골프장 도장판·배지)
// index.html 의 전역(S, C, emit, players, sc, hole, sheet, speak …)을 그대로 쓴다. 이 파일이 없어도 앱은 돈다.
// 돈·내기 요소는 넣지 않는다(12/20 결정).
(function(){
const css=document.createElement('style');css.textContent=`
.ms{border:2px dashed #f0c9a8;background:#fffaf4}.ms .mh{display:flex;align-items:center;gap:8px;font-size:13px;color:#a65a22;font-weight:800}.ms .mh button{margin-left:auto;font-size:13px;color:var(--mute);padding:8px}
.ms .mt{font-size:18px;font-weight:800;line-height:1.35;margin:4px 0 10px}.ms .ch{display:flex;flex-wrap:wrap;gap:8px}.ms .ch button,.ms .ch span{min-height:42px;padding:0 14px;border-radius:999px;background:#fff;border:2px solid var(--line);font-weight:800;font-size:15px;display:inline-flex;align-items:center}
.ms .ch .on{background:#f6c445;border-color:#f6c445;color:#4a3200}.ms .prev{border-top:1px solid #f0dcc8;margin-top:12px;padding-top:10px;font-size:14px;color:var(--mute)}.ms .prev .ch{margin-top:8px}
.emo{display:flex;justify-content:space-between;gap:4px;margin:12px 0}.emo button{flex:1;height:48px;border-radius:14px;background:#fff;font-size:24px;box-shadow:0 1px 3px rgba(0,0,0,.06)}.emo button:active{transform:scale(1.15)}
.fly{position:fixed;bottom:90px;z-index:60;pointer-events:none;text-align:center;font-size:54px;line-height:1;animation:gkfly 2.4s ease-out forwards}.fly small{display:block;font-size:13px;font-weight:800;background:rgba(20,40,30,.85);color:#fff;border-radius:99px;padding:4px 10px;margin-top:6px}
@keyframes gkfly{0%{transform:translateY(40px) scale(.4);opacity:0}15%{transform:none;opacity:1}100%{transform:translateY(-62vh) rotate(12deg);opacity:0}}
.aw{text-align:center;background:linear-gradient(150deg,#173f30,#2f7d5f 60%,#e07a35);color:#fff;border-radius:22px;padding:28px 18px;animation:gkpop .5s cubic-bezier(.2,1.5,.4,1)}.aw img{display:block;margin:4px auto;width:112px;height:112px;border-radius:50%;object-fit:cover;background:#fff}.aw .e{font-size:46px;line-height:1.2}.aw h3{font-size:27px;margin:8px 0 4px}.aw p{margin:6px 0 0;font-size:16px;line-height:1.5}
@keyframes gkpop{0%{transform:scale(.7);opacity:0}100%{transform:none;opacity:1}}
.st{display:grid;grid-template-columns:repeat(auto-fill,minmax(92px,1fr));gap:10px}.st div{aspect-ratio:1;border-radius:50%;border:3px double #c0392b;color:#c0392b;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;font-size:12px;font-weight:800;line-height:1.25;padding:10px;overflow:hidden}.st div:nth-child(3n){transform:rotate(-7deg)}.st div:nth-child(3n+1){transform:rotate(5deg)}.st small{font-weight:600;font-size:10px;opacity:.8}
.bdg{display:grid;grid-template-columns:repeat(3,1fr);gap:10px}.bdg div{text-align:center;font-size:12px;font-weight:700;line-height:1.35;border-radius:14px;padding:10px 4px;background:var(--g2)}.bdg div i{display:block;font-style:normal;font-size:30px;line-height:1.3}.bdg .no{opacity:.45;filter:grayscale(1);background:#f0f2f1}.bdg small{display:block;font-weight:500;color:var(--mute)}
@media(prefers-reduced-motion:reduce){.fly,.aw{animation-duration:.01s}.fly{opacity:0}}`;document.head.appendChild(css);

const hash=s=>{let h=2166136261;for(let i=0;i<s.length;i++){h^=s.charCodeAt(i);h=Math.imul(h,16777619)}h^=h>>>13;h=Math.imul(h,1540483477);return (h^h>>>15)>>>0};
const D=(p,i)=>{const v=sc(p,i);return v?v-hole(i).par:null};

// ---------- 홀 미션 ----------
// a(선수, 홀) 가 있으면 점수로 저절로 판정, team 은 모두 함께 성공·실패
const teamSum=i=>players().reduce((s,p)=>s+(D(p.id,i)||0),0);
const M=[
 {t:'보기 이하로 막아라!',a:(p,i)=>D(p,i)<=1},
 {t:'지난 홀보다 잘 쳐라!',a:(p,i)=>D(p,i-1)!==null&&D(p,i)<D(p,i-1),ok:i=>i>0},
 {t:'🤝 팀 미션! 다 함께 더블보기 없이 끝내기',team:1,a:(p,i)=>players().every(q=>D(q.id,i)<=1),ok:()=>players().length>1},
 {t:'🤝 팀 미션! 우리 중 한 명은 꼭 파 이상 하기',team:1,a:(p,i)=>players().some(q=>D(q.id,i)<=0),ok:()=>players().length>1},
 {t:'🤝 팀 미션! 모두의 오버파를 합쳐 사람 수 이하로',team:1,a:(p,i)=>teamSum(i)<=players().length,ok:()=>players().length>1},
 {t:'3퍼트 없이 홀아웃'},{t:'벌타 없이 홀아웃'},{t:'첫 퍼트를 깃대 하나 거리 안에 붙이기'},
 {t:'치기 전에 떨어질 곳을 말하고, 그쪽으로 보내기'},{t:'동반자에게 진심 어린 칭찬 한마디 하기'},{t:'홀아웃하고 나만의 세리머니 보여 주기'},
 {t:'이번 홀 샷마다 스스로 별명 붙여 부르기'},{t:'"아이고" 한 번도 안 하고 홀아웃'},{t:'홀 끝날 때까지 핑계 금지!'},
 {t:'티샷 페어웨이 지키기',p:[4,5]},{t:'티샷은 힘 70%로 부드럽게',p:[4,5]},{t:'벙커에 한 번도 안 들어가기',p:[4,5]},{t:'세 번 안에 그린 근처까지 가기',p:[5]},
 {t:'티샷 한 번에 그린 올리기',p:[3]},{t:'깃대에 가장 가까이 붙인 한 사람만 성공!',p:[3]},{t:'퍼터는 두 번까지만',p:[3]}];
function mission(i){const h=hole(i),L=M.filter(m=>(!m.p||m.p.includes(h.par))&&(!m.ok||m.ok(i))),n=(S.mr&&S.mr[i]||[0])[0];
  const o=L.map((m,k)=>[hash(S.room+'/'+i+'/'+k),m]).sort((a,b)=>a[0]-b[0]).map(x=>x[1]);return o[n%o.length]}
function star(p,i){const m=mission(i);if(m.a)return holeDone(i)&&!!m.a(p,i);const v=((S.ms||{})[i]||{})[p];return !!(v&&v[0])}
const stars=p=>{let n=0;for(let i=0;i<NH();i++)if(star(p,i))n++;return n};
const answered=i=>Object.values((S.ms||{})[i]||{}).some(v=>v[0]);
function chips(i){const m=mission(i),P=players();
  if(m.a)return holeDone(i)?`<div class="ch">${P.map(p=>`<span class="${star(p.id,i)?'on':''}">${star(p.id,i)?'⭐ ':''}${esc(p.n)}</span>`).join('')}</div>`:`<div class="mute" style="font-size:13px">점수를 넣으면 저절로 판정해요</div>`;
  return `<div class="ch">${P.map(p=>`<button data-f="ms|${i}|${p.id}" aria-pressed="${star(p.id,i)}" class="${star(p.id,i)?'on':''}">${star(p.id,i)?'⭐ ':''}${esc(p.n)}</button>`).join('')}</div>`}
function holeCard(i){if(!C.fun||!players().length)return'';const m=mission(i),pv=i-1;
  const ask=pv>=0&&holeDone(pv)&&!mission(pv).a&&!answered(pv);
  return `<div class="card ms"><div class="mh">🎲 ${i+1}번 홀 미션<button data-f="mr|${i}">다른 미션 ↻</button></div><div class="mt">${esc(m.t)}</div>${m.a?'':'<div class="mute" style="font-size:13px;margin:-4px 0 8px">성공한 사람 이름을 누르면 별을 받아요</div>'}${chips(i)}
   ${ask?`<div class="prev">지난 홀 미션 “${esc(mission(pv).t)}” 성공한 사람은?<div class="ch">${players().map(p=>`<button data-f="ms|${pv}|${p.id}">${esc(p.n)}</button>`).join('')}<button data-f="ms|${pv}|_">아무도 없음</button></div></div>`:''}
   ${players().some(p=>stars(p.id))?`<div class="mute" style="font-size:14px;margin-top:10px">${players().map(p=>`${esc(p.n)} ⭐${stars(p.id)}`).join(' · ')}</div>`:''}</div>${emoBar()}`}

// ---------- 이모지 던지기 (골프콩 서버로 연결됐을 때만: ntfy 는 하루 횟수 제한이 있음) ----------
const EM=['👏','🔥','😂','😱','🍀','🫣'];let last=0;
const emoBar=()=>SRV&&players().length>1?`<div class="emo" role="group" aria-label="동반자 폰에 이모지 던지기">${EM.map(e=>`<button data-f="em|${e}" aria-label="${e} 던지기">${e}</button>`).join('')}</div>`:'';
function fly(e,n){if(!EM.includes(e)||document.querySelectorAll('.fly').length>14)return;const d=document.createElement('div');d.className='fly';d.style.left=8+Math.random()*70+'%';d.textContent=e;if(n){const s=document.createElement('small');s.textContent=String(n).slice(0,10);d.appendChild(s)}document.body.appendChild(d);setTimeout(()=>d.remove(),2500)}

// ---------- 실시간 공유 ----------
function put(o){if(!(o.h>=0&&o.h<40)||typeof o.ts!=='number')return;
  if(o.t==='mr'){S.mr=S.mr||{};const c=S.mr[o.h];if(!c||o.ts>=c[1])S.mr[o.h]=[o.v|0,o.ts]}
  else{S.ms=S.ms||{};const m=S.ms[o.h]=S.ms[o.h]||{},c=m[o.id];if(!c||o.ts>=c[1])m[o.id]=[o.v?1:0,o.ts]}}
function apply2(o,live){if(o.t==='ms'||o.t==='mr'){put(o);return true}
  if(o.t==='em'){if(live&&o.by!==ME&&C.fun&&Math.abs(now()-o.ts)<60000)fly(o.e,o.n);return true}return false}
const snap=()=>({ms:S.ms,mr:S.mr});
function unsnap(d){for(const h in d.mr||{})put({t:'mr',h:+h,v:d.mr[h][0],ts:d.mr[h][1]});for(const h in d.ms||{})for(const id in d.ms[h])put({t:'ms',h:+h,id,v:d.ms[h][id][0],ts:d.ms[h][id][1]})}
function seed(){const a=[];for(const h in S.mr||{})a.push({t:'mr',h:+h,v:S.mr[h][0],ts:S.mr[h][1]});for(const h in S.ms||{})for(const id in S.ms[h])a.push({t:'ms',h:+h,id,v:S.ms[h][id][0],ts:S.ms[h][id][1]});return a}

// ---------- 오늘의 칭호 ----------
function titles(){const P=players().map(p=>{const d=[],v=[];for(let i=0;i<NH();i++){const x=D(p.id,i);if(x!==null){d.push([i,x]);v.push(x)}}
    const n=v.length,av=n?v.reduce((a,b)=>a+b,0)/n:0,by=(q)=>{const y=d.filter(([i])=>hole(i).par===q).map(x=>x[1]);return y.length?y.reduce((a,b)=>a+b,0)/y.length:99};
    let back=0,run=0,best=0;d.forEach(([i,x],k)=>{if(k&&d[k-1][1]>=2&&x<=0)back++;run=x<=0?run+1:0;best=Math.max(best,run)});
    const half=NH()/2,F=d.filter(x=>x[0]<half),B=d.filter(x=>x[0]>=half),sum=a=>a.reduce((s,x)=>s+x[1],0);
    return{p,n,tot:v.reduce((a,b)=>a+b,0),bird:v.filter(x=>x<0).length,par:v.filter(x=>x===0).length,bog:v.filter(x=>x===1).length,big:v.filter(x=>x>=3).length,sd:n?Math.sqrt(v.reduce((a,b)=>a+(b-av)**2,0)/n):0,p3:by(3),p5:by(5),back,best,swing:F.length===half&&B.length===half?sum(F)-sum(B):0,star:C.fun?stars(p.id):0,str:d.reduce((s,[i])=>s+sc(p.id,i),0)}}).filter(x=>x.n);
  if(!P.length)return[];const T=[
   ['👑','오늘의 챔피언',x=>P.length>1&&P.filter(y=>y.tot===Math.min(...P.map(z=>z.tot))).length===1&&P.every(y=>y.n===x.n)&&x.tot===Math.min(...P.map(z=>z.tot))?1:0,x=>`${x.str}타, 오늘은 아무도 못 말렸습니다`],
   ['🐦','버디 사냥꾼',x=>x.bird,x=>`버디 이상 ${x.bird}개! 새들이 긴장했습니다`],
   ['🪃','오뚝이',x=>x.back,x=>`무너진 다음 홀에 바로 파! ${x.back}번이나 일어섰습니다`],
   ['🚀','뒷심왕',x=>x.swing>=3?x.swing:0,x=>`후반에 ${x.swing}타를 줄였습니다. 몸이 이제 풀렸어요`],
   ['⭐','미션 해결사',x=>x.star>=3?x.star:0,x=>`미션 별 ${x.star}개를 모았습니다`],
   ['🔥','연속 파 행진',x=>x.best>=3?x.best:0,x=>`${x.best}홀 연속 파 이상. 잠깐 프로가 다녀갔습니다`],
   ['🎯','파3 장인',x=>x.p3<=.5?2-x.p3:0,()=>'짧은 홀에서는 누구보다 침착했습니다'],
   ['💪','파5 정복자',x=>x.p5<=.75?2-x.p5:0,()=>'긴 홀일수록 강했습니다'],
   ['⚡','전반 스타터',x=>x.swing<=-3?-x.swing:0,x=>`전반이 ${-x.swing}타 더 좋았습니다. 9홀이면 챔피언감`],
   ['🎢','롤러코스터',x=>x.big&&(x.par||x.bird)?x.sd:0,()=>'천국과 지옥을 오간 라운드. 옆에서 제일 재밌었습니다'],
   ['🧱','파 수집가',x=>x.par>=3?x.par:0,x=>`파 ${x.par}개를 차곡차곡 모았습니다`],
   ['🍞','보기 플레이어의 정석',x=>x.bog>=4?x.bog:0,x=>`보기 ${x.bog}개. 이 꾸준함이 무섭습니다`],
   ['🌿','그린피 본전왕',x=>P.length>1&&x.str===Math.max(...P.map(z=>z.str))?1:0,x=>`${x.str}번이나 휘둘렀습니다. 오늘 제일 알차게 논 사람`]];
  const got=new Map();for(const [e,t,f,w] of T){const L=P.filter(x=>!got.has(x.p.id)&&f(x)>0).sort((a,b)=>f(b)-f(a));if(L.length)got.set(L[0].p.id,{p:L[0].p,e,t,w:w(L[0])})}
  P.forEach(x=>{if(!got.has(x.p.id))got.set(x.p.id,{p:x.p,e:'😄',t:'분위기 메이커',w:'점수보다 중요한 걸 맡았습니다'})});
  const r=[...got.values()],c=r.findIndex(x=>x.t==='오늘의 챔피언');if(c>=0)r.push(r.splice(c,1)[0]);return r}
function ceremony(){const L=titles();if(!L.length){toast('점수를 넣은 뒤에 열 수 있어요');return}let k=-1;
  const box=sheet(`<h2 style="margin-top:12px">🏆 오늘의 시상식</h2><div id="awb"></div><div style="height:12px"></div><button class="btn o" data-w="n"></button>`,(t,close)=>{if(t.dataset.w==='n'){if(k>=L.length){close();return}step()}})||document.querySelector('.sheet:last-of-type');
  const b=box.querySelector('#awb'),bt=box.querySelector('[data-w]');
  function step(){k++;hush();if(k>=L.length){b.innerHTML=`<div class="card">${L.map(x=>`<div class="pl">${avatar(x.p,'wow','av sm')}<div class="nm"><b>${x.e} ${esc(x.t)}</b><small>${esc(x.p.n)}</small></div></div>`).join('')}</div>`;bt.textContent='닫기';return}
    const x=L[k];b.innerHTML=`<div class="aw"><div class="e">${x.e}</div>${avatar(x.p,'wow','')}<h3>${esc(x.t)}</h3><b style="font-size:20px">${esc(x.p.n)}</b><p>${esc(x.w)}</p></div>`;bt.textContent=k===L.length-1?'모두 보기':`다음 상 (${k+1}/${L.length})`;
    speak([],`${x.t}! ${x.p.n}. ${x.w}`,(x.p.vo==='off'?'hyelee':x.p.vo))}
  step()}
function cardBtn(){const P=players(),done=P.length&&P.some(p=>tot(p.id).n>=Math.min(9,NH()));return done?`<button class="btn o" data-f="aw" style="margin:12px 0 0;background:linear-gradient(90deg,#c0392b,#e07a35)">🏆 시상식 시작 — 오늘의 칭호는?</button>`:''}

// ---------- 도장깨기 ----------
const base=n=>String(n||'').replace(/ 두 바퀴$/,'');
function visits(){const V={};HIST.forEach(r=>{if(!r.players.some(p=>p.k>=Math.min(9,r.pars.length)))return;const slug=String(r.key||'').split(/[|#]/)[0];
    let c=slug&&slug!=='occ'&&slug!=='free'?KSITE[slug]:null;if(!c&&!slug)c=Object.values(KSITE).find(x=>x.name&&(base(r.course)===x.name||base(r.course).startsWith(x.name+' ')));
    const nm=slug==='occ'||/^올림픽CC/.test(r.course)?'올림픽CC':c?c.name:base(r.course),k=c?c.slug:nm,v=V[k]=V[k]||{n:nm,sido:c?c.sido:nm==='올림픽CC'?'경기':'',c:0,d:r.date};v.c++;if(r.date<v.d)v.d=r.date});return Object.values(V).sort((a,b)=>a.d<b.d?1:-1)}
const LV=[[0,'병아리 골퍼'],[1,'첫 도장'],[3,'동네 탐험가'],[7,'주말 원정대'],[15,'전국구 골퍼'],[30,'도장깨기 고수'],[60,'살아 있는 골프 지도'],[100,'전설의 백 도장']];
function badges(nm){let r=0,b=0,e=0,h1=0,b3=0,win=0,nod=0,win3=0,u100=0,u90=0;const V=visits();
  HIST.forEach(x=>{const p=x.players.find(q=>q.n===nm);if(!p||p.k<Math.min(9,x.pars.length))return;r++;const d=p.sc.map((v,i)=>v?v-x.pars[i]:null);let run=0,m=0;d.forEach((q,i)=>{if(q===null)return;if(p.sc[i]===1)h1++;if(q<=-2)e++;if(q<0)b++;run=q<=0?run+1:0;m=Math.max(m,run)});if(m>=3)b3++;if(d.every(q=>q===null||q<=1))nod++;
    const O=x.players.filter(q=>q.k===p.k);if(O.length>1&&O.every(q=>q===p||q.d>p.d))win++;if(p.k===18&&p.s<100)u100++;if(p.k===18&&p.s<90)u90++});
  return[['🌱','첫 라운드','9홀 이상 마치기',r>=1],['🐦','첫 버디','버디 하나 잡기',b>=1],['🦅','이글의 눈','이글 이상',e>=1],['🕳️','홀인원','한 번에 쏙!',h1>=1],['🔥','파 행진','3홀 연속 파 이상',b3>=1],['🛡️','더블 없는 날','한 라운드 내내',nod>=1],['👑','첫 1등','동반자를 모두 이기기',win>=1],['💯','백돌이 졸업','18홀 99타 이하',u100>=1],['🎩','보기 플레이어','18홀 89타 이하',u90>=1],['🎂','버디 열 개','모두 합쳐 10개',b>=10],['🗺️','도장 다섯 개','골프장 5곳',V.length>=5],['🚄','팔도 유람','5개 시·도',new Set(V.map(v=>v.sido).filter(Boolean)).size>=5]]}
let who=null;
function names(){const c={};HIST.forEach(r=>r.players.forEach(p=>c[p.n]=(c[p.n]||0)+1));return Object.keys(c).sort((a,b)=>c[b]-c[a]).slice(0,6)}
function album(){if(!Object.keys(KSITE).length)return'';const V=visits(),N=V.length,l=LV.filter(x=>N>=x[0]).pop(),nx=LV.find(x=>N<x[0]),L=names(),mine=typeof myNm==='function'?myNm():'';if(!L.includes(who))who=L.includes(mine)?mine:L[0];
  const S0={};V.forEach(v=>{if(v.sido)S0[v.sido]=(S0[v.sido]||0)+1});const B=who?badges(who):[];
  return `<div class="card"><h2>🗺️ 전국 도장깨기</h2><p style="margin:0 0 10px"><b style="font-size:20px">${l[1]}</b> · 도장 ${N}개${nx?`<br><span class="mute" style="font-size:14px">${nx[0]-N}곳 더 가면 ‘${nx[1]}’</span>`:''}</p>
   ${N?`<div class="st">${V.slice(0,24).map(v=>`<div>${esc(v.n.replace(/\s*\(.*\)|\s+[A-Za-z][A-Za-z .&']*$/g,'').slice(0,14))}<small>${v.d.slice(2).replace(/-/g,'.')}${v.c>1?' · '+v.c+'번':''}</small></div>`).join('')}</div>${N>24?`<p class="mute" style="font-size:13px">외 ${N-24}곳</p>`:''}<p class="mute" style="font-size:14px;margin:12px 0 0">${Object.entries(S0).sort((a,b)=>b[1]-a[1]).map(([k,n])=>`${esc(k)} ${n}`).join(' · ')}</p>`:'<p class="mute" style="margin:0">9홀 이상 마치면 그 골프장 도장이 찍혀요.</p>'}</div>
  ${who?`<div class="card"><h2>🎖️ 배지 ${B.filter(b=>b[3]).length}/${B.length}</h2>${L.length>1?`<div style="margin-bottom:10px">${L.map(n=>`<button class="chip" data-f="who|${esc(n)}" style="${n===who?'background:var(--g);color:#fff':''}">${esc(n)}</button>`).join('')}</div>`:''}<div class="bdg">${B.map(b=>`<div class="${b[3]?'':'no'}"><i>${b[0]}</i>${b[1]}<small>${b[2]}</small></div>`).join('')}</div></div>`:''}`}

document.addEventListener('click',e=>{const t=e.target.closest('[data-f]');if(!t)return;const [k,a,...r]=t.dataset.f.split('|'),b=r.join('|');
  if(k==='aw'){ceremony();return}
  if(k==='who'){who=[a,...r].join('|');render();return}
  if(!S||!S.course)return;
  if(k==='ms'){const on=!star(b,+a)||b==='_';emit({t:'ms',h:+a,id:b,v:on?1:0});if(on&&b!=='_'&&S.players[b]){toast(`⭐ ${S.players[b].n} 미션 성공!`);if(navigator.vibrate)navigator.vibrate(30)}render()}
  if(k==='mr'){emit({t:'mr',h:+a,v:((S.mr&&S.mr[a]||[0])[0])+1});render()}
  if(k==='em'){if(now()-last<900)return;last=now();fly(a,'나');emit({t:'em',e:a,n:(typeof myNm==='function'&&myNm())||'동반자'})}});
window.FUN={holeCard,cardBtn,album,titles,apply:apply2,snap,unsnap,seed};
if(typeof render==='function'&&!document.querySelector('.sheet')&&!document.querySelector('input:focus'))render();
})();
