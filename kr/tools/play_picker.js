// ===== 전국 골프장 선택 (kr/play.html 전용, make_play.py 가 메인 앱 스크립트 안에 넣음) =====
const KRB=/\/kr\/[^/]*$/.test(location.pathname)?'':'kr/';
const KR_FIRST=(()=>{try{return localStorage.getItem('kr-round-v1')==null}catch(e){return false}})();
let KIDX=null;
function courseH(d,subs){let hs=[];subs.forEach(k=>{hs=hs.concat(d.courses[k].holes)});
  return hs.map(h=>{const st=h.strategy||{};return{m:h.m,par:h.par,hc:h.hc||'-',t:st.t||'',sh:st.sh||(h.par===3?'P':'S'),plan:st.plan||[],tips:st.tips||[],g:h.green||null,tee:h.tee||null,ln:h.line||null,hz:(h.hazards||[]).filter(z=>z.p).map(z=>[z.k,z.p[0],z.p[1]])}})}
function subName(d,subs){return subs.map(k=>d.courses[k].name).filter(Boolean).join(' → ')}
function updTitle(){const el=document.getElementById('cname');if(el)el.textContent=CN+' 라운드 ▾';document.title='골프콩 · '+CN}
function syncCourse(){const c=S.cdef,nh=c&&c.H&&c.H.length?c.H:OCC_H;if(H!==nh){H=nh;CN=c?c.name:'올림픽CC'}updTitle()}
function applyCourse(def){
  S.greensBy=S.greensBy||{};const oldKey=S.cdef?S.cdef.key:'occ';S.greensBy[oldKey]=S.greens||{};
  S.cdef=def;const key=def?def.key:'occ';let g=S.greensBy[key];
  if(!g){g={};if(def)def.H.forEach((h,i)=>{if(h.g)g[i]=h.g.slice()})}
  S.greens=g;S.pins={};syncCourse();
  S.holesN=NH();
  if(S.cur>=S.holesN)S.cur=0;S.picked=true;save();render()}
async function setCourse(key,fromRoom){
  if(!key||key==='occ'){applyCourse(null);if(!fromRoom)pub({op:'course',c:'occ'});return}
  const [slug,sub]=key.split('|');
  try{const d=await (await fetch(KRB+'courses/'+encodeURIComponent(slug)+'.json')).json();
    const subs=(sub||'0').split(',').map(Number);
    const sn=subName(d,subs);
    applyCourse({key,slug,name:d.name+(sn?' '+sn:''),H:courseH(d,subs),bb:d.bb||null,c:d.lat?[d.lat,d.lon]:null});
    if(!fromRoom)pub({op:'course',c:key})}
  catch(e){alert('골프장 정보를 불러오지 못했어요. 인터넷 연결을 확인해 주세요.')}}
async function openPick(){
  if(!KIDX){try{KIDX=(await (await fetch(KRB+'courses.json')).json()).courses.filter(c=>c.complete)}catch(e){alert('골프장 목록을 불러오지 못했어요.');return}}
  let q='',sel=null,det=null;const box=document.createElement('div');box.id='pick';document.body.appendChild(box);
  const close=()=>box.remove();
  const norm=x=>String(x||'').toLowerCase().replace(/\s|컨트리클럽|골프클럽|cc|gc/g,'');
  const draw=()=>{const nq=norm(q);const L=KIDX.filter(c=>!nq||norm(c.name+c.sido+c.sgg).includes(nq));
    box.innerHTML=`<div class="ph"><div class="wrap"><button class="x" data-x="1">닫기</button><h2>골프장 고르기</h2><p>홀 공략이 있는 ${KIDX.length+1}곳 · 공략은 사실 정보로 자동 작성한 참고용</p></div></div>
    <div class="wrap"><input id="pq" type="search" placeholder="이름이나 지역 (예: 뉴서울, 용인)" value="${esc(q)}" style="margin-top:12px" aria-label="골프장 검색">
    ${!nq||norm('올림픽cc 경기').includes(nq)?`<button class="pr" data-k="occ"><div style="flex:1"><b>올림픽CC</b><small>9홀 · 코스 그림·음성 안내 포함</small></div></button>`:''}
    ${L.map(c=>`<button class="pr ${sel===c.slug?'on':''}" data-s="${esc(c.slug)}"><div style="flex:1"><b>${esc(c.name)}</b><small>${esc([c.sido,c.sgg].filter(Boolean).join(' '))}${c.holes?' · '+c.holes+'홀':''}</small></div></button>
      ${sel===c.slug?`<div class="sub">${det?subOpts(det).map(o=>`<button data-k="${esc(c.slug+'|'+o.k)}">${esc(o.t)}</button>`).join(''):'<span class="note">불러오는 중…</span>'}</div>`:''}`).join('')}
    <p class="note">코스 그림 대신 홀 모양 아이콘을 보여 줘요. 그린 위치가 지도에 있는 홀은 GPS 거리가 바로 나오고, 없는 홀은 '그린 위치 저장'으로 직접 찍으면 돼요.</p></div>`;
    const pq=box.querySelector('#pq');pq.oninput=e=>{q=e.target.value;const p=pq.selectionStart;draw();const n=box.querySelector('#pq');n.focus();n.setSelectionRange(p,p)}};
  function subOpts(d){const cs=d.courses,o=[];cs.forEach((c,i)=>{if(c.holes.length>=9&&c.holes.every(h=>h.par&&h.m))o.push({k:String(i),t:(c.name||'전체')+` (${c.holes.length}홀)`})});
    const nine=cs.map((c,i)=>i).filter(i=>cs[i].holes.length===9&&cs[i].holes.every(h=>h.par&&h.m));
    if(nine.length>=2)nine.forEach(a=>nine.forEach(b=>{if(a!==b)o.push({k:a+','+b,t:`${cs[a].name||'A'} → ${cs[b].name||'B'} (18홀)`})}));return o}
  box.addEventListener('click',async e=>{const b=e.target.closest('button');if(!b)return;
    if(b.dataset.x){close();return}
    if(b.dataset.k){const scored=S.players.some(p=>(S.scores[p.id]||[]).some(Boolean));
      if(scored&&!confirm('지금 라운드의 스코어는 그대로 두고 홀 정보만 바뀌어요. 바꿀까요? (새 라운드는 설정의 새 라운드 시작)'))return;
      close();await setCourse(b.dataset.k);return}
    if(b.dataset.s){if(sel===b.dataset.s){sel=null;det=null;draw();return}sel=b.dataset.s;det=null;draw();
      try{det=await (await fetch(KRB+'courses/'+encodeURIComponent(sel)+'.json')).json()}catch(e){det={courses:[]}}
      const o=subOpts(det);if(o.length===1){close();await setCourse(sel+'|'+o[0].k);return}draw()}});
  draw();
}
document.addEventListener('click',e=>{if(e.target.closest('[data-pick]')){e.preventDefault();e.stopPropagation();openPick()}},true);
// ---- 홀 위성 지도 (OSM 홀 위치가 있는 골프장) ----
function holeMapHTML(i){const h=hole(i);if(!h.g||!(h.tee||h.ln))return `<div class="hmap hsvg">${holeSVG(h.sh||'S',h,i+1)}</div><p class="mute" style="text-align:center;font-size:12px;margin:4px 0 0">이 골프장은 홀 위치 지도 정보가 아직 없어요. 그린에서 '지금 위치 = 그린'을 누르면 다음부터 거리가 나와요.</p>`;
  return `<div class="hmapl" data-hi="${i}" role="img" aria-label="${i+1}번 홀 위성 지도"></div><p class="mute" style="font-size:11px;margin:4px 2px 0">위성 지도 © Esri · 홀 선 © OpenStreetMap · ⚪티 🟠그린${h.hz&&h.hz.length?' 🟡벙커 🔵물':''}</p>`}
let KRL=null;
function krLeaflet(cb){if(window.L&&window.L.map){cb();return}if(KRL){KRL.push(cb);return}KRL=[cb];
  if(!document.querySelector('link[href*="leaflet"]')){const css=document.createElement('link');css.rel='stylesheet';css.href='https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.css';document.head.appendChild(css)}
  const sc=document.createElement('script');sc.src='https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet.min.js';sc.onload=()=>{const q=KRL;KRL=null;q.forEach(f=>f())};sc.onerror=()=>{KRL=null};document.head.appendChild(sc)}
function drawHoleMaps(){const els=[...document.querySelectorAll('.hmapl:not([data-on])')];if(!els.length)return;
  krLeaflet(()=>{const Lf=window.L;els.forEach(el=>{if(el.dataset.on||!el.isConnected)return;el.dataset.on=1;const h=hole(+el.dataset.hi);if(!h)return;
    const m=Lf.map(el,{zoomControl:false,attributionControl:false,scrollWheelZoom:false});
    Lf.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',{maxZoom:20,maxNativeZoom:19}).addTo(m);
    const ln=(h.ln&&h.ln.length>1?h.ln.slice(0,-1):[h.tee]).concat([h.g]);
    Lf.polyline(ln,{color:'#fff',weight:3,dashArray:'7 7',opacity:.9}).addTo(m);
    (h.hz||[]).forEach(([k,a,b])=>Lf.circleMarker([a,b],{radius:6,weight:1.5,color:'#fff',fillOpacity:.95,fillColor:k==='bunker'?'#f2d27a':k==='out_of_bounds'?'#d94b4b':'#2f80ed'}).addTo(m));
    Lf.circleMarker(ln[0],{radius:8,weight:3,color:'#18231d',fillColor:'#fff',fillOpacity:1}).addTo(m);
    Lf.circleMarker(h.g,{radius:9,weight:3,color:'#fff',fillColor:'#e07a35',fillOpacity:1}).addTo(m);
    m.fitBounds(Lf.latLngBounds(ln).pad(0.18))})})}
new MutationObserver(()=>{if(!isOCC())drawHoleMaps()}).observe(document.body,{childList:true,subtree:true});
//--BOOT--
if(KRB===''){try{if(KR_FIRST){const o=JSON.parse(localStorage.getItem('occ-round-v1')||'null');if(o){
  if(o.players&&!S.players.length)S.players=o.players.map(p=>Object.assign({},p));
  if(o.custom&&!S.custom)S.custom=o.custom;if(o.vo)S.vo=o.vo;
  if(o.greens){S.greensBy=S.greensBy||{};S.greensBy.occ=o.greens;if(!S.cdef)S.greens=Object.assign({},o.greens)}
  save();render()}}}catch(e){}
if(!S.picked&&!S.cdef)openPick();}
