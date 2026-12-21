// 골프콩 — 방 앨범 사진·영상 내려받기 (라운드 화면과 앨범 페이지가 같이 씀)
// GKSave.open(items, urlOf, title)
//   items: 서버 목록 항목 {id,k:'p'|'v',ct,sz,h,who,t}
//   urlOf: id => 파일 주소
// 1) 서버에서 파일을 받아 두고  2) 버튼을 누르면 사진 앱에 저장(공유 시트) 또는 파일/ZIP으로 저장
(function(){
const CRC=(()=>{const t=new Uint32Array(256);for(let n=0;n<256;n++){let c=n;for(let k=0;k<8;k++)c=c&1?0xEDB88320^(c>>>1):c>>>1;t[n]=c>>>0}return t})();
function crc32(u8){let c=0xFFFFFFFF;for(let i=0;i<u8.length;i++)c=CRC[(c^u8[i])&255]^(c>>>8);return(c^0xFFFFFFFF)>>>0}
// 압축 없이 묶는 ZIP (사진·영상은 이미 압축돼 있어서 이걸로 충분)
async function zip(files){const enc=new TextEncoder(),parts=[],cen=[];let off=0;
  const d=new Date(),dt=((d.getHours()<<11)|(d.getMinutes()<<5)|(d.getSeconds()>>1))&0xFFFF,dd=(((d.getFullYear()-1980)<<9)|((d.getMonth()+1)<<5)|d.getDate())&0xFFFF;
  for(const f of files){const data=new Uint8Array(await f.arrayBuffer()),name=enc.encode(f.name),crc=crc32(data);
    const lh=new DataView(new ArrayBuffer(30));lh.setUint32(0,0x04034b50,true);lh.setUint16(4,20,true);lh.setUint16(6,0x0800,true);lh.setUint16(8,0,true);lh.setUint16(10,dt,true);lh.setUint16(12,dd,true);
    lh.setUint32(14,crc,true);lh.setUint32(18,data.length,true);lh.setUint32(22,data.length,true);lh.setUint16(26,name.length,true);lh.setUint16(28,0,true);
    parts.push(lh.buffer,name,data);
    const ch=new DataView(new ArrayBuffer(46));ch.setUint32(0,0x02014b50,true);ch.setUint16(4,20,true);ch.setUint16(6,20,true);ch.setUint16(8,0x0800,true);ch.setUint16(10,0,true);ch.setUint16(12,dt,true);ch.setUint16(14,dd,true);
    ch.setUint32(16,crc,true);ch.setUint32(20,data.length,true);ch.setUint32(24,data.length,true);ch.setUint16(28,name.length,true);ch.setUint32(42,off,true);
    cen.push(ch.buffer,name);off+=30+name.length+data.length}
  let cl=0;cen.forEach(b=>cl+=b.byteLength);
  const end=new DataView(new ArrayBuffer(22));end.setUint32(0,0x06054b50,true);end.setUint16(8,files.length,true);end.setUint16(10,files.length,true);end.setUint32(12,cl,true);end.setUint32(16,off,true);
  return new Blob([...parts,...cen,end.buffer],{type:'application/zip'})}
const ext=m=>{const c=m.ct||'';return m.k==='v'?(c.includes('quicktime')?'mov':c.includes('webm')?'webm':'mp4'):c.includes('png')?'png':c.includes('webp')?'webp':'jpg'};
const nameOf=(m,k)=>`golfkong_${String(k+1).padStart(3,'0')}_${String((m.h|0)+1).padStart(2,'0')}H_${String(m.who||'').replace(/[^\w가-힣]/g,'')||'pic'}.${ext(m)}`;
const MB=n=>n>=1e9?(n/1e9).toFixed(1)+'GB':n>=1e6?Math.round(n/1e6)+'MB':Math.max(1,Math.round(n/1e3))+'KB';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function dl(blob,name){const u=URL.createObjectURL(blob),a=document.createElement('a');a.href=u;a.download=name;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),60000)}
const mobile=/iPhone|iPad|iPod|Android/i.test(navigator.userAgent)||(navigator.platform==='MacIntel'&&navigator.maxTouchPoints>1);
const css=`.gks{position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:90;display:flex;align-items:flex-end;justify-content:center;font-family:inherit}
.gks>div{background:#fff;color:#17231c;width:100%;max-width:560px;border-radius:20px 20px 0 0;padding:18px 16px calc(18px + env(safe-area-inset-bottom));max-height:85vh;overflow:auto}
.gks h3{margin:0 0 6px;font-size:19px}.gks p{margin:0 0 12px;color:#6b7a71;font-size:14px;line-height:1.5}
.gks .bar{height:10px;border-radius:6px;background:#e8f1ec;overflow:hidden;margin:8px 0 14px}.gks .bar i{display:block;height:100%;background:#1f5a43;width:0;transition:width .2s}
.gks button{display:flex;align-items:center;justify-content:center;width:100%;height:52px;border-radius:14px;font:inherit;font-weight:800;font-size:16px;border:0;margin:0 0 8px;cursor:pointer;background:#e8f1ec;color:#1f5a43}
.gks button.o{background:#e07a35;color:#fff}.gks button:disabled{opacity:.4}`;
function box(){if(!document.getElementById('gks-css')){const s=document.createElement('style');s.id='gks-css';s.textContent=css;document.head.appendChild(s)}
  const b=document.createElement('div');b.className='gks';b.innerHTML='<div></div>';document.body.appendChild(b);return b}
async function open(items,urlOf,title){items=(items||[]).slice().sort((a,b)=>(a.h-b.h)||(a.t-b.t));if(!items.length)return;
  const b=box(),c=b.firstChild;let stop=false;const close=()=>{stop=true;b.remove()};
  const total=items.reduce((s,m)=>s+(m.sz||0),0);
  c.innerHTML=`<h3>📥 ${esc(title||'사진·영상 저장')}</h3><p>${items.length}개${total?' · 약 '+MB(total):''} 받는 중… 화면을 켜 두세요.</p><div class="bar"><i></i></div><button data-g="x">취소</button>`;
  b.onclick=e=>{const t=e.target.closest('[data-g]');if(t&&t.dataset.g==='x')close()};
  const files=[];let got=0,fail=0;
  for(let k=0;k<items.length;k++){if(stop)return;const m=items[k];
    try{const r=await fetch(urlOf(m.id));if(!r.ok)throw r.status;const bl=await r.blob();got+=bl.size;
      files.push(new File([bl],nameOf(m,k),{type:m.ct||bl.type||'application/octet-stream'}))}catch(e){fail++}
    const i=c.querySelector('.bar i');if(i)i.style.width=Math.round((k+1)/items.length*100)+'%'}
  if(stop)return;
  if(!files.length){c.innerHTML=`<h3>저장하지 못했어요</h3><p>인터넷 연결을 확인하고 다시 눌러 주세요.</p><button data-g="x">닫기</button>`;return}
  // 공유 시트로 한 번에 보낼 묶음 (아이폰은 너무 많으면 실패해서 나눔)
  const canShare=f=>{try{return !!(navigator.canShare&&navigator.canShare({files:f}))}catch(e){return false}};
  const groups=[];if(mobile&&canShare(files.slice(0,1))){let g=[],gs=0;for(const f of files){if(g.length&&(g.length>=20||gs+f.size>150e6)){groups.push(g);g=[];gs=0}g.push(f);gs+=f.size}if(g.length)groups.push(g)}
  const one=files.length===1;
  c.innerHTML=`<h3>✅ ${files.length}개 준비됐어요</h3><p>${fail?`${fail}개는 받지 못했어요. `:''}${groups.length?'<b>사진 앱에 저장</b>을 누른 뒤 공유 창에서 "이미지 저장"·"동영상 저장"(안드로이드는 "갤러리"·"파일")을 고르세요.':'파일로 저장돼요. 릴스 편집 앱에서 바로 불러 쓰면 돼요.'}</p>
    ${groups.map((g,k)=>`<button class="o" data-g="s${k}">📲 사진 앱에 저장${groups.length>1?` (${k+1}/${groups.length} · ${g.length}개)`:''}</button>`).join('')}
    <button class="${groups.length?'':'o'}" data-g="f">⬇️ ${one?'파일로 저장':'ZIP 파일로 한 번에 받기'} (${MB(got)})</button><button data-g="x">닫기</button>`;
  b.onclick=async e=>{const t=e.target.closest('[data-g]');if(!t)return;const a=t.dataset.g;
    if(a==='x'){close();return}
    if(a[0]==='s'){const g=groups[+a.slice(1)];try{await navigator.share({files:g});t.textContent='✔ 보냈어요';t.disabled=true}catch(err){if(!err||err.name!=='AbortError')alert('공유 창을 열지 못했어요. 아래 "파일로 받기"를 눌러 주세요.')}return}
    if(a==='f'){if(one){dl(files[0],files[0].name);return}t.disabled=true;t.textContent='ZIP 만드는 중…';
      try{const z=await zip(files);const d=new Date();dl(z,`golfkong_album_${d.getFullYear()}${String(d.getMonth()+1).padStart(2,'0')}${String(d.getDate()).padStart(2,'0')}.zip`);t.textContent='⬇️ 다시 받기';t.disabled=false}
      catch(err){t.textContent='ZIP을 만들지 못했어요 (용량이 너무 커요)';}}}}
window.GKSave={open,zip};
})();
