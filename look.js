// 골프콩 사진 화면 (12/21 시안 A 기본 화면 + D 점수 입력 + E 라운드 앨범)
// index.html 의 화면 함수(render, holeView, cardView, startView, avatar)를 감싼다. C.look==='classic' 이거나 이 파일이 없으면 예전 화면 그대로.
// 사진: img/photo/*.webp — Adobe Stock 무료 컬렉션에서 이용 등록한 사진을 앱 크기로 줄인 것. 다른 곳에 따로 나눠 쓰지 말 것.
(function(){
const on=()=>C.look!=='classic',PH='img/photo/';
const lk=document.createElement('link');lk.rel='stylesheet';lk.href='https://fonts.googleapis.com/css2?family=Nanum+Myeongjo&display=swap&text=0123456789m%E2%80%93';document.head.appendChild(lk);
const css=document.createElement('style');css.textContent=`
body.lk{--g:#1c3f66;--g2:#e8eef5;--o:#8f4f12;--ink:#17212b;--mute:#5b6672;--line:#e2e6ea;--bg:#f5f6f8;--sun:#ffd48a;--num:'Nanum Myeongjo','Apple SD Gothic Neo',serif}
body.lk header{background:var(--g)}body.lk .card{box-shadow:none;border-radius:16px}body.lk .btn.near,body.lk .dmapb,body.lk .camb{background:var(--g)!important}
body.lk .ini{display:inline-flex;align-items:center;justify-content:center;background:var(--g2);color:var(--g);font-weight:700;font-size:19px;border-radius:50%}
body.lk .av.sm.ini{font-size:15px}body.lk .rav.ini{border-radius:16px;font-size:34px;background:rgba(255,255,255,.92)}body.lk .aw .ini{width:96px;height:96px;font-size:40px;margin:8px auto;display:flex;background:rgba(255,255,255,.95)}
body.lk .aw{background:linear-gradient(rgba(20,30,44,.45),rgba(20,30,44,.72)),url(${PH}dusk.webp) center 30%/cover}
body.lk .hero{position:relative;background:linear-gradient(rgba(16,32,52,.5),rgba(16,32,52,.28) 45%,rgba(16,32,52,.7)),var(--ph) center 62%/cover;text-align:left;padding:calc(env(safe-area-inset-top) + 24px) 0 24px;min-height:300px;display:flex}
body.lk .hero .wrap{width:100%;display:flex;flex-direction:column;justify-content:space-between;gap:120px;align-items:flex-start}body.lk .hero .crew{display:none}body.lk .hero .logo{font-size:26px}body.lk .hero p{font-size:19px;font-weight:700;opacity:1}
body.lk input.t~img,body.lk .row>img.av.sm{display:none}
/* 홀 화면 */
body.lkh{background:#17212b}body.lkh #app{position:relative;background:var(--bg)}
body.lkh .phbg{position:absolute;left:0;right:0;top:0;height:100vh;height:100svh;z-index:0;overflow:hidden;background:#1c3f66 var(--ph) center/cover}
body.lkh .phbg:before,body.lkh .phbg:after{content:'';position:absolute;left:0;right:0}
body.lkh .phbg:before{top:0;height:46%;background:linear-gradient(rgba(14,30,50,.78),rgba(14,30,50,.5) 55%,rgba(14,30,50,0))}body.lkh .phbg:after{bottom:0;height:52%;background:linear-gradient(rgba(24,18,10,0),rgba(24,18,10,.66) 44%,rgba(24,18,10,.86))}
body.lkh header{position:relative;background:none}body.lkh #app>.wrap{position:relative;z-index:1}
body.lkh .tabs{background:none;padding:0;gap:18px;margin-top:0}body.lkh .tabs button{flex:none;color:#fff;font-weight:500;height:44px;padding:0;border-radius:0}body.lkh .tabs button.on{background:none;box-shadow:inset 0 -2px #fff;color:#fff;font-weight:800}
.ph{display:flex;flex-direction:column;color:#fff;min-height:calc(100vh - 116px - env(safe-area-inset-top));min-height:calc(100svh - 116px - env(safe-area-inset-top))}
.ph1{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;padding-top:10px}.pn{font-family:var(--num);font-size:112px;line-height:1;letter-spacing:-6px;font-weight:400;margin:0}.pi{text-align:right;font-size:15px;line-height:1.5;padding-top:12px}
.pi .s{display:flex;gap:8px;justify-content:flex-end;align-items:center;flex-wrap:wrap}.ph .parb{background:rgba(14,30,50,.62);color:#fff;min-height:36px;padding:0 13px;font-size:15px}.pi .gps{justify-content:flex-end;color:#fff}.pi .gps .big{color:#fff}.pi .gps button.dmapb{background:rgba(14,30,50,.62)!important;border:1px solid rgba(255,255,255,.55);box-shadow:none}
.pi .ht{font-weight:500;margin-top:6px}
.ph2{margin-top:auto;display:grid;gap:16px 10px;padding-top:40px}.pk{min-width:0;text-align:left;color:#fff;min-height:112px;display:flex;flex-direction:column;align-items:stretch;justify-content:flex-start;padding:0}
.pk b{font-size:16px;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.pk .n{font-family:var(--num);font-size:54px;line-height:1.12;min-height:62px}.pk .n.e{border-bottom:1.5px solid #fff;min-height:0;height:48px;margin:0 14px 13px 0;font:700 15px/60px Pretendard,-apple-system,"Apple SD Gothic Neo",sans-serif}
.pk .b1,.pk .b2{color:var(--sun)}.pk small{font-size:14px;font-weight:500;white-space:nowrap}
.ph .res{color:#fff;text-align:left;font-size:15px;margin:4px 0 0}.ph .res b{color:#fff!important}.ph3{display:flex;justify-content:space-between;align-items:center;padding:10px 0 calc(14px + env(safe-area-inset-bottom))}.ph3 button{min-height:52px;font-size:18px;font-weight:800;color:#fff;padding:0 2px}.ph3 button.q{font-size:16px;font-weight:500}.ph3 button:disabled{visibility:hidden}
.under{padding:14px 0 28px}body.lk .strip button.c{background:var(--g);color:#fff}
/* 점수 고르기 */
.pick{position:fixed;inset:0;z-index:45;color:#fff;background:#1b2a14 linear-gradient(rgba(40,26,44,.66),rgba(16,28,12,.12) 28%,rgba(16,28,12,.62) 58%,rgba(16,28,12,.86)),url(${PH}dusk.webp) center/cover;background:linear-gradient(rgba(40,26,44,.66),rgba(16,28,12,.12) 28%,rgba(16,28,12,.62) 58%,rgba(16,28,12,.86)),#1b2a14 url(${PH}dusk.webp) center/cover;display:flex;justify-content:center;overflow:auto}
.pick>div{width:100%;max-width:520px;padding:calc(env(safe-area-inset-top) + 12px) 20px calc(env(safe-area-inset-bottom) + 18px);display:flex;flex-direction:column;min-height:100%;box-sizing:border-box}
.pkt{display:flex;justify-content:space-between;align-items:center;font-size:16px;font-weight:600}.pkt button{min-height:48px;color:#fff;font-weight:700}.pick h2{margin:auto 0 0;text-align:center;font-size:22px;font-weight:700;padding-top:20px}
.dial{display:grid;grid-template-columns:1fr 1.2fr 2.2fr 1.2fr 1fr;align-items:center;height:190px}.dial button{color:#fff;font-family:var(--num);height:110px;padding:0;font-size:34px;line-height:1}.dial button.m{font-size:50px}.dial button.c{font-size:150px;height:180px;letter-spacing:-6px}.dial button:disabled{visibility:hidden}
.pick .go{height:60px;border-radius:30px;background:#fff;color:#1b2a14;font-size:20px;font-weight:800;width:100%}.pko{display:flex;gap:6px 16px;flex-wrap:wrap;margin-top:14px}.pko button{color:#fff;font-size:16px;min-height:44px;padding:0}.pko b{color:var(--sun)}.pick #rx{z-index:60}
body.lk #rx{z-index:60}
/* 라운드 앨범 */
.r9{display:grid;grid-template-columns:repeat(3,1fr);gap:3px;border-radius:16px;overflow:hidden;margin:12px 0}.r9 button{position:relative;aspect-ratio:1.12;padding:0;background:#17241a center/cover;color:#fff;overflow:hidden}.r9 button:before{content:'';position:absolute;inset:0;background:linear-gradient(rgba(18,28,12,.05),rgba(18,28,12,.74))}.r9 .h{position:absolute;left:0;top:0;padding:5px 10px;background:rgba(18,28,12,.74);font-size:14px;font-weight:700}.r9 .v{position:absolute;right:12px;bottom:4px;font-family:var(--num);font-size:42px;line-height:1.1}.r9 .now{background:#17241a}.r9 .now:before{display:none}.r9 .now .t{position:absolute;left:10px;bottom:10px;font-size:15px;font-weight:700}
.pkf{display:flex;flex-direction:column;align-items:flex-start;gap:4px;min-width:0}.pkf b{max-width:100%}.pkav{width:34px;height:34px;border-radius:50%;object-fit:cover;flex:0 0 34px;border:2px solid rgba(255,255,255,.85);background:#fff}
.micf{flex:0 0 74px;margin:0 auto;width:74px;height:74px;padding:0!important;border-radius:50%;background:#e07a35;color:#fff;font-size:28px;line-height:1;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:2px;box-shadow:0 6px 18px rgba(0,0,0,.35);border:0}.micf span{font-size:10px;font-weight:800}.micf.rec{background:#d94b4b;animation:micp 1s infinite}@keyframes micp{50%{transform:scale(1.08)}}
@media(max-height:640px){.pn{font-size:84px}.ph2{padding-top:18px}.dial{height:150px}.dial button.c{font-size:112px}}`;document.head.appendChild(css);

// 시간·계절에 맞는 사진. 홀 3개마다 바뀐다
function photo(i){const d=new Date(),h=d.getHours(),w=[10,11,0,1].includes(d.getMonth());
  const L=h>=4&&h<10?(w?['frost','dune']:['dune','bay']):h<16&&h>=10?(w?['bay','dune','frost']:['bay','coast','dune']):h<19&&h>=16?['dusk','dune']:['dusk'];return PH+L[Math.floor((i||0)/3)%L.length]+'.webp'}
const setPh=u=>document.body.style.setProperty('--ph',`url(${u})`);

let lastKey='';const O={render,holeView,cardView,startView,avatar};
// 고른 캐릭터 얼굴을 그대로 쓴다 (예전엔 이름 첫 글자였음)
avatar=function(p,mood,cls){return O.avatar(p,mood,cls)};
render=function(){const b=document.body,L=on(),h=L&&S&&!HOME&&S.course&&view==='hole';b.classList.toggle('lk',L);b.classList.toggle('lkh',!!h);if(L)setPh(photo(h?S.cur:0));const key=h?S.room+'/'+S.cur:HOME?'home':view,y=key===lastKey?scrollY:0;lastKey=key;O.render();if(L)scrollTo(0,y);  // 홀 번호 줄의 scrollIntoView 가 화면을 밀지 않게
  if(h){const d=document.createElement('div');d.className='phbg';$('#app').prepend(d)}};
startView=function(){const s=O.startView();return on()?s.replace('<div class="logo">⛳ 골프콩</div>','<div class="logo">골프콩</div>').replace('캐릭터와 목소리는 시작 후 얼굴을 눌러 바꿔요','목소리와 사진은 시작 후 메뉴에서 바꿔요'):s};
holeView=function(){if(!on())return O.holeView();const i=S.cur,h=hole(i),P=players(),n=P.length,occ=S.course.key.startsWith('occ');
  let res='';if(holeDone(i)&&n>1&&C.ref){const ss=P.map(p=>sc(p.id,i)),mn=Math.min(...ss),W=P.filter(p=>sc(p.id,i)===mn);res=`<div class="res">${W.length===n?'무승부':(W.length===1?'위너 ':'공동 위너 ')+`<b>${W.map(p=>esc(p.n)).join(', ')}</b>`}${trig(i)&&i<NH()-1?' · 다음 홀 <b>배판</b>':''}</div>`}
  return `<section class="ph"><div class="ph1"><h2 class="pn" aria-label="${i+1}번 홀">${i+1}</h2><div class="pi"><div class="s"><button class="parb" data-a="par" aria-label="이 홀 파 바꾸기">파${h.par} ✎</button>${h.m?`<span>${h.m}m</span>`:''}${h.hc?`<span>핸디 ${h.hc}</span>`:''}</div>${isBae(i)?'<div class="ht">🔥 배판</div>':h.t?`<div class="ht">${esc(h.t)}</div>`:''}${distLine(i)}</div></div>
   <div class="ph2" style="grid-template-columns:repeat(${Math.max(2,Math.min(4,n||2))},minmax(0,1fr))">${n?P.map(p=>{const v=sc(p.id,i),T=tot(p.id);return `<button class="pk" data-lk="${p.id}" aria-label="${esc(p.n)} ${v?v+'타 '+lblOf(v,h.par)+', 고치기':'점수 넣기'}"><span class="pkf">${O.avatar(p,v?moodOf(v,h.par):'happy','pkav')}<b>${esc(p.n)}</b></span><span class="n ${v?KC[kind(v,h.par)]:'e'}">${v||'입력'}</span><small>${T.n?`${T.s}타 ${fmtD(T.d)}`:'&nbsp;'}</small></button>`}).join(''):'<p>메뉴에서 선수를 추가하세요.</p>'}</div>${res}
   <div class="ph3"><button class="q" data-a="prev" ${i?'':'disabled'}>‹ ${i}번 홀</button>${n?`<button class="micf ${recOn?'rec':''}" data-a="mic" aria-label="말로 점수 넣기">${recOn?'●':'🎤'}<span>${recOn?'듣는 중':'말로 입력'}</span></button>`:''}${i<NH()-1?`<button data-a="next">다음 홀 →</button>`:`<button data-v="card">결과 보기 →</button>`}</div></section>
  <div class="under"><div class="strip">${S.course.holes.map((x,k)=>`<button data-h="${k}" class="${k===i?'c':''} ${holeDone(k)?'d':''}" aria-label="${k+1}번 홀">${k+1}</button>`).join('')}</div>
   ${n?`<div class="card"><div class="tools" style="flex-wrap:wrap;margin:0">${P.some(p=>!sc(p.id,i))?'<button data-a="allpar" style="flex:1 0 100%;height:48px">남은 사람 모두 파</button>':''}<button data-a="caddie"><img src="${cadImg('happy')}" alt="" style="width:22px;height:22px;border-radius:50%;object-fit:cover;vertical-align:-6px;margin-right:4px">캐디</button><button data-a="mic" class="${recOn?'rec':''}">${recOn?'● 듣는 중…':'🎤 말로 입력'}</button>${MEDIA_OK?'<button data-a="media" class="camb">📷 사진</button>':''}</div>${mediaStrip(i)}</div>`:''}
   ${window.FUN?FUN.holeCard(i):''}
   <details class="card tip"${S.tipOpen?' open':''}><summary>${i+1}번 홀 공략 ${occ?'<button class="say" data-a="guide" aria-label="공략 음성으로 듣기">🔊 듣기</button>':''}</summary><div class="hm">${occ&&MAPS[i%9]?`<img src="${MAPS[i%9]}" alt="${i+1}번 홀 코스 그림">`:holeSVG(h.sh||'S',h,i+1)}</div>${h.plan&&h.plan.length?`<ul>${h.plan.map(x=>`<li>${esc(x)}</li>`).join('')}</ul>`:''}${fixLink(i)}</details></div>`};

// 라운드 앨범: 그 홀에 올린 사진이 있으면 그 사진, 없으면 스톡 사진
cardView=function(){const c=O.cardView();if(!on())return c;const P=players(),me=P.find(p=>p.n===myNm())||P[0],n=NH();if(!me||!P.some(p=>tot(p.id).n))return c;const M=Object.values(S.media||{}).sort((a,b)=>a.t-b.t),T=[1,2,3,4,5,6,8,9];
  const a=S.cur>=9&&n>9?9:0,b=Math.min(n,a+9);let g='';for(let i=a;i<b;i++){const m=MEDIA_OK&&S.mk&&M.find(x=>x.h===i),v=sc(me.id,i),u=m?mURL(m.th||m.id):PH+'t'+T[i%8]+'.webp';
    g+=i===S.cur&&!v?`<button class="now" data-go="${i}"><span class="h">${i+1}</span><span class="t">지금 여기</span></button>`:`<button data-go="${i}" style="background-image:url('${u}')" aria-label="${i+1}번 홀 ${v?v+'타':'아직'}"><span class="h">${i+1}</span>${v?`<span class="v">${v}</span>`:''}</button>`}
  return `<div class="r9">${g}</div><p class="mute" style="margin:0 2px;font-size:14px">${esc(me.n)}님의 ${a?'후반':'라운드'} · 홀에서 📷 사진을 올리면 그 칸이 바뀌어요</p>`+c};

// 점수 고르기
let box=null,cur=null;
function close(){if(box){box.remove();box=null;cur=null}}
function draw(){const {id,i,v}=cur,p=S.players[id],h=hole(i),P=players(),l=lblOf(v,h.par),k=kind(v,h.par),word=k==='triple4'?v+'타로':k==='hio'?'홀인원으로':l+'로';
  const nb=(x,c)=>`<button class="${c}" data-n="${x}" ${x<1||x>15?'disabled':''} aria-label="${x}타">${x}</button>`;
  box.innerHTML=`<div role="dialog" aria-modal="true" aria-label="${esc(p.n)} 점수 고르기"><div class="pkt"><button data-x="1">닫기</button><span>파${h.par}${h.m?' · '+h.m+'m':''}</span></div><h2>${esc(p.n)}, ${i+1}번 홀 몇 타?</h2>
   <div class="dial">${nb(v-2,'')}${nb(v-1,'m')}<button class="c" data-s="1" aria-label="${v}타 기록">${v}</button>${nb(v+1,'m')}${nb(v+2,'')}</div><button class="go" data-s="1">${word} 기록</button>
   <div class="pko">${P.filter(q=>q.id!==id).map(q=>{const w=sc(q.id,i);return `<button data-p="${q.id}">${esc(q.n)} ${w?`<b>${w}</b>`:'–'}</button>`}).join('')}${sc(id,i)?'<button data-c="1" style="margin-left:auto">점수 지우기</button>':''}</div></div>`}
function open(id){if(!S||!S.players[id])return;const i=S.cur;cur={id,i,v:sc(id,i)||hole(i).par};if(!box){box=document.createElement('div');box.className='pick';box.addEventListener('click',e=>{const t=e.target.closest('button');if(!t)return;e.stopPropagation();const d=t.dataset;
    if(d.x){close();return}if(d.n){cur.v=+d.n;draw();return}if(d.p){open(d.p);return}
    if(!S||S.cur!==cur.i){close();return}
    if(d.c){const id=cur.id;close();setScore(id,0);return}
    if(d.s){const {id,i,v}=cur;setScore(id,v);const nx=players().find(q=>!sc(q.id,i));if(nx)open(nx.id);else close()}});document.body.appendChild(box)}draw()}
document.addEventListener('click',e=>{const t=e.target.closest('[data-lk]');if(t)open(t.dataset.lk)});
document.addEventListener('keydown',e=>{if(e.key==='Escape')close()});
window.LOOK={toggle:v=>{C.look=v;save();close();render()}};
if(!document.querySelector('.sheet')&&!document.querySelector('input:focus'))render();
})();
