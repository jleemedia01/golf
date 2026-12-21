// 골프콩 API — 라운드 실시간 공유(방 = Durable Object), 사진·영상 공유와 라운드 앨범
import { DurableObject } from 'cloudflare:workers';

// ---------- 방: 점수·선수 메시지 기록 + 실시간 전달(WebSocket) ----------
export class Room extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec('CREATE TABLE IF NOT EXISTS ops (s INTEGER PRIMARY KEY AUTOINCREMENT, o TEXT NOT NULL, t INTEGER NOT NULL)');
    this.sql.exec('CREATE TABLE IF NOT EXISTS meta (k TEXT PRIMARY KEY, v TEXT NOT NULL)');
  }
  // 방 열쇠: 새 방은 처음 들어온 폰(방을 만든 폰)의 열쇠로 잠기고, 그 뒤로는 열쇠(초대 QR·링크에 붙은 것) 없이 못 봄.
  // 열쇠 없이 이미 기록이 쌓인 예전 방은 그대로 열어 둠 (이미 들어와 있는 폰이 쫓겨나지 않게, 60일 뒤 저절로 지워짐)
  key() { const r = this.sql.exec("SELECT v FROM meta WHERE k='key'").toArray()[0]; return r ? r.v : null; }
  gate(u) {
    const k = u.searchParams.get('k') || '', key = this.key();
    if (key) return k === key;
    if (/^[a-z0-9]{8,16}$/.test(k) && this.last() === 0) this.sql.exec("INSERT OR REPLACE INTO meta (k, v) VALUES ('key', ?)", k);
    return true;
  }
  last() { const r = this.sql.exec('SELECT MAX(s) AS m FROM ops').toArray()[0]; return (r && r.m) || 0; }
  async fetch(req) {
    const u = new URL(req.url);
    if (!this.gate(u)) return Response.json({ error: 'key' }, { status: 403 });
    if (req.headers.get('Upgrade') === 'websocket') {
      const pair = new WebSocketPair();
      this.ctx.acceptWebSocket(pair[1]);
      pair[1].send(JSON.stringify({ hello: 1, last: this.last() }));
      return new Response(null, { status: 101, webSocket: pair[0] });
    }
    if (req.method === 'POST') {
      const txt = await req.text();
      if (txt.length > 400000) return Response.json({ error: 'too big' }, { status: 413 });
      let a = JSON.parse(txt); if (!Array.isArray(a)) a = [a];
      a = a.filter(o => o && typeof o === 'object').slice(0, 500);
      const cnt = this.sql.exec('SELECT COUNT(*) AS c FROM ops').toArray()[0].c;
      if (cnt + a.length > 20000) return Response.json({ error: 'room full' }, { status: 429 });
      const now = Date.now(), out = [];
      for (const o of a) {
        const body = JSON.stringify(o);
        if (body.length > 60000) continue;
        this.sql.exec('INSERT INTO ops (o, t) VALUES (?, ?)', body, now);
        out.push({ s: this.last(), o });
      }
      if (out.length) {
        const msg = JSON.stringify({ ops: out });
        for (const ws of this.ctx.getWebSockets()) { try { ws.send(msg) } catch (e) {} }
        const al = await this.ctx.storage.getAlarm();
        if (!al) await this.ctx.storage.setAlarm(now + 60 * 86400e3);  // 60일 뒤 방 정리
      }
      return Response.json({ ok: true, last: this.last(), n: out.length });
    }
    const since = Math.max(0, parseInt(u.searchParams.get('since') || '0', 10) || 0);
    const rows = this.sql.exec('SELECT s, o FROM ops WHERE s > ? ORDER BY s LIMIT 3000', since).toArray();
    return Response.json({ ops: rows.map(r => ({ s: r.s, o: JSON.parse(r.o) })), last: this.last() });
  }
  webSocketMessage(ws, m) { if (m === 'ping') ws.send('pong'); }
  webSocketClose(ws, code) { try { ws.close(code, 'bye') } catch (e) {} }
  async alarm() { await this.ctx.storage.deleteAll(); }
}
// 저장소: Workers KV (MEDIA)
//   f:<rk>:<id>      파일 본문 (metadata: {ct, size})
//   m:<rk>:<id>      목록용 항목 (값 없음, metadata에 정보)
//   s:<rk>           앨범용 라운드 요약(코스·선수·스코어) JSON
// rk = 방 번호 + "-" + 방 열쇠 (초대 링크에만 있는 무작위 글자)
const RK = /^\d{6}-[a-z0-9]{8,16}$/;
const ID = /^[a-z0-9]{6,24}$/;

function cors(req, env) {
  const o = req.headers.get('Origin') || '';
  const ok = (env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim()).includes(o);
  return {
    'Access-Control-Allow-Origin': ok ? o : 'https://jleemedia01.github.io',
    'Access-Control-Allow-Methods': 'GET,POST,PUT,DELETE,OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type,X-Meta,Range,Authorization,X-Key',
    'Access-Control-Expose-Headers': 'Content-Range,Accept-Ranges,Content-Length,Content-Disposition',
    'Access-Control-Max-Age': '86400', 'Vary': 'Origin'
  };
}
const J = (h, d, s = 200) => new Response(JSON.stringify(d), { status: s, headers: { ...h, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
const rid = () => [...crypto.getRandomValues(new Uint8Array(10))].map(b => 'abcdefghijkmnpqrstuvwxyz23456789'[b % 32]).join('');
const clip = (s, n) => String(s ?? '').slice(0, n);

export default {
  async fetch(req, env) {
    const h = cors(req, env);
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: h });
    const u = new URL(req.url), p = u.pathname.split('/').filter(Boolean);
    try {
      if (p[0] !== 'api') return J(h, { ok: true, name: 'golfkong-api', rooms: true, keep: Math.max(2, Math.min(3650, +env.KEEP_DAYS || 60)), tts: !!env.TYPECAST_API_KEY, scan: !!env.AI, login: !!(env.KAKAO_REST && env.KAKAO_SECRET) });
      // 카카오 로그인 (선택): 기록을 계정에 보관. 방 참가에는 필요 없음
      if (p[1] === 'kakao') return kakao(req, env, u, p, h);
      if (p[1] === 'me') return me(req, env, p, h);
      if (p[1] === 'tts') return tts(req, env, h);
      if (p[1] === 'scan') return scan(req, env, h);
      if (p[1] === 'voice') return voice(req, env, h);
      // 실시간 방: /api/room/<6자리>/ops (GET ?since=, POST)  ·  /api/room/<6자리>/ws (WebSocket)
      if (p[1] === 'room') {
        if (!/^\d{6}$/.test(p[2] || '')) return J(h, { error: 'bad room' }, 400);
        const stub = env.ROOM.get(env.ROOM.idFromName(p[2]));
        if (p[3] === 'ws') return stub.fetch(req);
        if (p[3] === 'ops') {
          const r = await stub.fetch(req);
          return new Response(r.body, { status: r.status, headers: { ...h, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } });
        }
        return J(h, { error: 'not found' }, 404);
      }
      // 캐디 입장: 캐디 폰의 QR(캐디 코드 7자리)을 손님이 찍으면 그 방 앨범에 사진·영상만 올릴 수 있게 됨
      if (p[1] === 'caddie') return caddie(req, env, p, h);
      const rk = p[2];
      if (!RK.test(rk || '')) return J(h, { error: 'bad room' }, 400);

      // 파일 올리기: POST /api/r/<rk>/media   본문=파일, X-Meta: JSON(encodeURIComponent)
      if (p[1] === 'r' && p[3] === 'media' && req.method === 'POST') {
        const max = +env.MAX_BYTES || 24e6;
        const len = +req.headers.get('Content-Length') || 0;
        if (len > max) return J(h, { error: 'too big', max }, 413);
        const ct = clip(req.headers.get('Content-Type') || 'application/octet-stream', 60);
        if (!/^(image|video)\//.test(ct)) return J(h, { error: 'image or video only' }, 415);
        let meta = {};
        try { meta = JSON.parse(decodeURIComponent(req.headers.get('X-Meta') || '%7B%7D')); } catch (e) {}
        const n = (await env.MEDIA.list({ prefix: `m:${rk}:`, limit: 1000 })).keys.length;
        if (n >= (+env.MAX_ITEMS || 400)) return J(h, { error: 'room full' }, 429);
        const body = await req.arrayBuffer();
        if (!body.byteLength || body.byteLength > max) return J(h, { error: 'too big', max }, 413);
        const id = ID.test(meta.id || '') ? meta.id : rid();
        // 보관 기간: 올린 날부터 KEEP_DAYS일 뒤 자동 삭제 (그 전에 각자 내려받기)
        const ttl = Math.max(2, Math.min(3650, +env.KEEP_DAYS || 60)) * 86400;
        const m = { id, k: ct.startsWith('video') ? 'v' : 'p', ct, sz: body.byteLength, h: Math.max(0, Math.min(99, meta.h | 0)),
          by: clip(meta.by, 24), who: clip(meta.who, 24), w: meta.w | 0, hh: meta.hh | 0, d: +meta.d || 0, th: clip(meta.th, 24), t: Date.now(), x: Date.now() + ttl * 1000 };
        await env.MEDIA.put(`f:${rk}:${id}`, body, { metadata: { ct, size: body.byteLength }, expirationTtl: ttl });
        if (meta.thumb) return J(h, { ok: true, item: { id, thumb: 1 } });  // 동영상 미리보기 그림: 목록에는 안 넣음
        await env.MEDIA.put(`m:${rk}:${id}`, '', { metadata: m, expirationTtl: ttl });
        return J(h, { ok: true, item: m });
      }
      // 목록: GET /api/r/<rk>/media
      if (p[1] === 'r' && p[3] === 'media' && req.method === 'GET') {
        const out = []; let cursor;
        do {
          const r = await env.MEDIA.list({ prefix: `m:${rk}:`, cursor, limit: 1000 });
          r.keys.forEach(k => k.metadata && out.push(k.metadata)); cursor = r.list_complete ? null : r.cursor;
        } while (cursor);
        out.sort((a, b) => a.t - b.t);
        return J(h, { items: out });
      }
      // 파일 받기: GET /api/r/<rk>/f/<id>   (동영상용 Range 지원)
      if (p[1] === 'r' && p[3] === 'f' && ID.test(p[4] || '') && req.method === 'GET') {
        const r = await env.MEDIA.getWithMetadata(`f:${rk}:${p[4]}`, { type: 'arrayBuffer', cacheTtl: 3600 });
        if (!r.value) return J(h, { error: 'not found' }, 404);
        const buf = r.value, size = buf.byteLength, ct = (r.metadata || {}).ct || 'application/octet-stream';
        const base = { ...h, 'Content-Type': ct, 'Accept-Ranges': 'bytes', 'Cache-Control': 'public, max-age=31536000, immutable' };
        // ?dl=1 이면 브라우저가 바로 파일로 저장 (앨범의 '저장' 버튼이 실패할 때 쓰는 길)
        if (u.searchParams.has('dl')) {
          const ex = ct.includes('quicktime') ? 'mov' : ct.includes('webm') ? 'webm' : ct.startsWith('video') ? 'mp4' : ct.includes('png') ? 'png' : 'jpg';
          base['Content-Disposition'] = `attachment; filename="golfkong-${p[4]}.${ex}"`;
        }
        const range = req.headers.get('Range');
        const m = range && /bytes=(\d*)-(\d*)/.exec(range);
        if (m) {
          let a = m[1] === '' ? size - (+m[2]) : +m[1], b = m[1] === '' || m[2] === '' ? size - 1 : Math.min(+m[2], size - 1);
          if (a < 0) a = 0;
          if (a > b || a >= size) return new Response(null, { status: 416, headers: { ...base, 'Content-Range': `bytes */${size}` } });
          return new Response(buf.slice(a, b + 1), { status: 206, headers: { ...base, 'Content-Range': `bytes ${a}-${b}/${size}`, 'Content-Length': String(b - a + 1) } });
        }
        return new Response(buf, { headers: { ...base, 'Content-Length': String(size) } });
      }
      // 지우기: DELETE /api/r/<rk>/f/<id>?by=<올린 폰>
      if (p[1] === 'r' && p[3] === 'f' && ID.test(p[4] || '') && req.method === 'DELETE') {
        const k = `m:${rk}:${p[4]}`, cur = (await env.MEDIA.list({ prefix: k, limit: 1 })).keys[0];
        if (!cur) return J(h, { ok: true });
        if (cur.metadata && cur.metadata.by && cur.metadata.by !== u.searchParams.get('by')) return J(h, { error: 'not yours' }, 403);
        const th = cur.metadata && cur.metadata.th;
        await Promise.all([env.MEDIA.delete(k), env.MEDIA.delete(`f:${rk}:${p[4]}`), th && ID.test(th) ? env.MEDIA.delete(`f:${rk}:${th}`) : null]);
        return J(h, { ok: true });
      }
      // 라운드 요약(앨범용): PUT/GET /api/r/<rk>/snap
      if (p[1] === 'r' && p[3] === 'snap') {
        if (req.method === 'PUT') {
          const t = await req.text();
          if (t.length > 300000) return J(h, { error: 'too big' }, 413);
          JSON.parse(t);
          await env.MEDIA.put(`s:${rk}`, t);
          return J(h, { ok: true });
        }
        const t = await env.MEDIA.get(`s:${rk}`);
        return t ? new Response(t, { headers: { ...h, 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store' } }) : J(h, { error: 'not found' }, 404);
      }
      return J(h, { error: 'not found' }, 404);
    } catch (e) {
      return J(h, { error: String(e && e.message || e) }, 500);
    }
  }
};

// ---------- 캐디 ----------
// KV  cd:<코드>   캐디 정보 {n 이름, skh 비밀열쇠 해시, t}
//     cdh:<코드>  함께한 라운드 기록 [{r 방, c 코스, w 손님, t}] — 나중에 캐디 보상 계산용
// DO  'cd:<코드>' 캐디 폰이 지금 들어가 있는 방 (att: 들어감, out: 나감)  · 정해진 시간(CADDIE_HOURS) 지나면 저절로 빠짐
const CID = /^\d{7}$/;
async function sha(s) { const d = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(s)); return [...new Uint8Array(d)].map(x => x.toString(16).padStart(2, '0')).join(''); }
async function caddie(req, env, p, h) {
  const body = async () => { try { return await req.json() } catch (e) { return {} } };
  if (p[2] === 'new' && req.method === 'POST') {
    const b = await body(), n = clip(String(b.n || '').replace(/\s+/g, ' ').trim(), 16);
    if (!n) return J(h, { error: 'name' }, 400);
    let id = null;
    for (let k = 0; k < 6 && !id; k++) { const c = String(1000000 + crypto.getRandomValues(new Uint32Array(1))[0] % 9000000); if (!(await env.MEDIA.get('cd:' + c))) id = c; }
    if (!id) return J(h, { error: 'busy' }, 503);
    const sk = rid() + rid();
    await env.MEDIA.put('cd:' + id, JSON.stringify({ n, skh: await sha(sk), t: Date.now() }));
    return J(h, { ok: true, id, sk, n });
  }
  const id = p[2];
  if (!CID.test(id || '')) return J(h, { error: 'bad caddie' }, 400);
  const prof = await env.MEDIA.get('cd:' + id, { type: 'json' });
  if (!prof) return J(h, { error: 'no caddie' }, 404);
  const stub = env.ROOM.get(env.ROOM.idFromName('cd:' + id));
  const cur = async () => {
    const r = await stub.fetch('https://do/ops?since=0'), j = await r.json(); let a = null;
    for (const x of j.ops || []) { const o = x.o; if (o.t === 'att') a = o; else if (o.t === 'out' && a && o.room === a.room && o.at >= a.at) a = null; }
    return a && a.exp > Date.now() ? a : null;
  };
  const put = o => stub.fetch('https://do/ops', { method: 'POST', body: JSON.stringify([o]) });
  const mine = async () => (await sha(req.headers.get('X-Key') || '')) === prof.skh;
  // 손님 폰이 캐디 이름 확인
  if (!p[3] && req.method === 'GET') return J(h, { ok: true, n: prof.n });
  // 손님 폰이 캐디를 방에 들임
  if (p[3] === 'join' && req.method === 'POST') {
    const b = await body(), room = String(b.room || ''), mk = String(b.mk || '');
    if (!/^\d{6}$/.test(room) || !/^[a-z0-9]{8,16}$/.test(mk)) return J(h, { error: 'bad room' }, 400);
    const now = Date.now(), hrs = Math.max(1, Math.min(24, +env.CADDIE_HOURS || 6));
    await put({ t: 'att', room, mk, course: clip(b.course, 40), who: clip(b.who, 24), at: now, exp: now + hrs * 3600e3 });
    const hist = (await env.MEDIA.get('cdh:' + id, { type: 'json' })) || [];
    if (!hist.some(x => x.r === room && now - x.t < 12 * 3600e3)) {
      hist.push({ r: room, c: clip(b.course, 40), w: clip(b.who, 24), t: now });
      await env.MEDIA.put('cdh:' + id, JSON.stringify(hist.slice(-1000)));
    }
    return J(h, { ok: true, n: prof.n, hours: hrs });
  }
  // 내보내기: 캐디 본인(X-Key) 또는 그 방 사람(방 번호+방 열쇠)
  if (p[3] === 'out' && req.method === 'POST') {
    const b = await body(), a = await cur();
    if (!a) return J(h, { ok: true });
    if (!(await mine()) && !(b.room === a.room && b.mk === a.mk)) return J(h, { error: 'not allowed' }, 403);
    await put({ t: 'out', room: a.room, at: Date.now() });
    return J(h, { ok: true });
  }
  // 캐디 폰: 지금 들어가 있는 방 (비밀열쇠 필요)
  if (p[3] === 'now' && req.method === 'GET') {
    if (!(await mine())) return J(h, { error: 'key' }, 403);
    const a = await cur(), hist = (await env.MEDIA.get('cdh:' + id, { type: 'json' })) || [];
    return J(h, { ok: true, n: prof.n, rounds: hist.length, cur: a });
  }
  return J(h, { error: 'not found' }, 404);
}

// ---------- 카카오 로그인 ----------
const CB = 'https://golfkong-api.jleemedia01.workers.dev/api/kakao/cb';
const okRet = (env, r) => { try { const x = new URL(r); return (env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim()).includes(x.origin) ? x.origin + x.pathname : null } catch (e) { return null } };
async function kakao(req, env, u, p, h) {
  if (!env.KAKAO_REST || !env.KAKAO_SECRET) return J(h, { error: 'login not ready' }, 503);
  if (p[2] === 'login') {
    const ret = okRet(env, u.searchParams.get('ret') || '') || 'https://golfkong.jleemedia.co.kr/';
    const st = rid(); await env.MEDIA.put('st:' + st, ret, { expirationTtl: 600 });
    const q = new URLSearchParams({ client_id: env.KAKAO_REST, redirect_uri: CB, response_type: 'code', state: st });
    return Response.redirect('https://kauth.kakao.com/oauth/authorize?' + q, 302);
  }
  if (p[2] === 'cb') {
    const st = u.searchParams.get('state') || '', ret = (st && await env.MEDIA.get('st:' + st)) || 'https://golfkong.jleemedia.co.kr/';
    const back = (k, v) => Response.redirect(ret + '#' + k + '=' + encodeURIComponent(v), 302);
    const code = u.searchParams.get('code');
    if (!code) return back('kerr', u.searchParams.get('error') || 'cancel');
    const tr = await fetch('https://kauth.kakao.com/oauth/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=utf-8' },
      body: new URLSearchParams({ grant_type: 'authorization_code', client_id: env.KAKAO_REST, client_secret: env.KAKAO_SECRET, redirect_uri: CB, code }) });
    const tk = await tr.json().catch(() => ({}));
    if (!tk.access_token) return back('kerr', 'token');
    const ur = await fetch('https://kapi.kakao.com/v2/user/me', { headers: { Authorization: 'Bearer ' + tk.access_token } });
    const us = await ur.json().catch(() => ({}));
    if (!us.id) return back('kerr', 'user');
    const nick = clip((us.kakao_account && us.kakao_account.profile && us.kakao_account.profile.nickname) || (us.properties && us.properties.nickname) || '', 24);
    const sess = rid() + rid();
    await env.MEDIA.put('s:' + sess, JSON.stringify({ uid: String(us.id), nick, t: Date.now() }), { expirationTtl: 60 * 60 * 24 * 365 });
    return back('kl', sess);
  }
  return J(h, { error: 'not found' }, 404);
}
async function who(req, env) {
  const a = req.headers.get('Authorization') || '', t = a.startsWith('Bearer ') ? a.slice(7) : '';
  if (!/^[a-z0-9]{20}$/.test(t)) return null;
  const s = await env.MEDIA.get('s:' + t, { type: 'json' });
  return s ? { ...s, tok: t } : null;
}
async function me(req, env, p, h) {
  const w = await who(req, env);
  if (!w) return J(h, { error: 'login' }, 401);
  if (!p[2] && req.method === 'GET') {
    const hist = await env.MEDIA.get('h:' + w.uid, { type: 'json' });
    return J(h, { nick: w.nick, hist: hist || [] });
  }
  if (p[2] === 'hist' && req.method === 'PUT') {
    const txt = await req.text();
    if (txt.length > 900000) return J(h, { error: 'too big' }, 413);
    let arr; try { arr = JSON.parse(txt) } catch (e) { return J(h, { error: 'bad' }, 400) }
    if (!Array.isArray(arr)) return J(h, { error: 'bad' }, 400);
    await env.MEDIA.put('h:' + w.uid, JSON.stringify(arr.slice(0, 300)));
    return J(h, { ok: true, n: arr.length });
  }
  if (p[2] === 'logout' && req.method === 'POST') { await env.MEDIA.delete('s:' + w.tok); return J(h, { ok: true }) }
  // 기록 삭제(탈퇴): 서버에 보관한 기록과 로그인을 지운다
  if (!p[2] && req.method === 'DELETE') { await Promise.all([env.MEDIA.delete('h:' + w.uid), env.MEDIA.delete('s:' + w.tok)]); return J(h, { ok: true }) }
  return J(h, { error: 'not found' }, 404);
}

// ---------- 타입캐스트 음성 (미리 녹음해 둔 클립이 없는 문장: 거리·이름이 들어간 안내 등) ----------
const VOICES = { hyelee: 'tc_62e8f21e979b3860fe2f6a24', heesu: 'tc_6afe5f98176d7a1ba4cde0d0' };
async function tts(req, env, h) {
  if (!env.TYPECAST_API_KEY) return J(h, { error: 'tts off' }, 503);
  if (req.method !== 'POST') return J(h, { error: 'post only' }, 405);
  const o = req.headers.get('Origin') || '';
  if (!(env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim()).includes(o)) return J(h, { error: 'origin' }, 403);
  let b = {}; try { b = await req.json() } catch (e) {}
  const text = clip(String(b.text || '').replace(/\s+/g, ' ').trim(), 160), vo = VOICES[b.vo] ? b.vo : 'hyelee';
  if (!text) return J(h, { error: 'empty' }, 400);
  const dg = await crypto.subtle.digest('SHA-1', new TextEncoder().encode(vo + '|' + text));
  const key = 'tts:' + [...new Uint8Array(dg)].map(x => x.toString(16).padStart(2, '0')).join('');
  const hit = await env.MEDIA.get(key, { type: 'arrayBuffer', cacheTtl: 86400 });
  const aud = { ...h, 'Content-Type': 'audio/mpeg', 'Cache-Control': 'public, max-age=2592000' };
  if (hit) return new Response(hit, { headers: aud });
  // 하루 새로 만드는 횟수 제한 (크레딧 보호)
  const day = 'ttsn:' + new Date().toISOString().slice(0, 10), n = +(await env.MEDIA.get(day) || 0);
  if (n >= (+env.TTS_DAY_MAX || 1500)) return J(h, { error: 'limit' }, 429);
  await env.MEDIA.put(day, String(n + 1), { expirationTtl: 172800 });
  const r = await fetch('https://api.typecast.ai/v1/text-to-speech', { method: 'POST', headers: { 'X-API-KEY': env.TYPECAST_API_KEY, 'Content-Type': 'application/json' },
    body: JSON.stringify({ voice_id: VOICES[vo], text, model: 'ssfm-v30', language: 'kor', prompt: { emotion_type: 'preset', emotion_preset: 'normal', emotion_intensity: 1 }, output: { audio_format: 'mp3', audio_tempo: 1, target_lufs: -14 } }) });
  if (!r.ok) return J(h, { error: 'typecast ' + r.status }, 502);
  const buf = await r.arrayBuffer();
  await env.MEDIA.put(key, buf, { expirationTtl: 60 * 60 * 24 * 90 });
  return new Response(buf, { headers: aud });
}

// ---------- 스코어 사진 읽기: 캐디 태블릿(스마트스코어 등)·종이 스코어카드·스크린골프 결과 화면 → 선수별 홀 타수 ----------
async function scan(req, env, h) {
  if (!env.AI) return J(h, { error: 'scan off' }, 503);
  if (req.method !== 'POST') return J(h, { error: 'post only' }, 405);
  const o = req.headers.get('Origin') || '';
  if (!(env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim()).includes(o)) return J(h, { error: 'origin' }, 403);
  let b = {}; try { b = await req.json() } catch (e) {}
  const img = String(b.img || '');
  if (!/^data:image\/(jpeg|png|webp);base64,/.test(img) || img.length > 2_800_000) return J(h, { error: 'image' }, 400);
  const day = 'scann:' + new Date().toISOString().slice(0, 10), n = +(await env.MEDIA.get(day) || 0);
  if (n >= (+env.SCAN_DAY_MAX || 400)) return J(h, { error: 'limit' }, 429);
  await env.MEDIA.put(day, String(n + 1), { expirationTtl: 172800 });
  const names = (Array.isArray(b.names) ? b.names : []).map(x => clip(String(x), 16)).slice(0, 8);
  const pars = (Array.isArray(b.pars) ? b.pars : []).map(x => +x || 0).slice(0, 36);
  const prompt = `이 사진은 한국 골프 스코어 화면이다(골프장 캐디 태블릿 스마트스코어 화면, 종이 스코어카드, 또는 스크린골프 결과 화면).
표를 칸 그대로 옮겨 적어라. 계산하거나 바꾸지 마라.
- "pars": PAR(파) 줄이 보이면 그 홀별 숫자. 안 보이면 [].
- 선수마다 "cells": 홀 칸에 적힌 글자 그대로(예 "0", "+1", "-1", "5", "●"). 빈칸은 "".
- 전반(OUT)·후반(IN)·합계(TOTAL) 칸은 빼고 홀 칸만, 1번 홀부터 순서대로. 후반 표가 따로 있으면 이어서.
- 이 방 선수 이름: ${names.join(', ') || '(모름)'} — 사진의 이름이 이 중 한 사람이면 그 이름을 써라.
반드시 JSON만 출력: {"pars":[...],"players":[{"name":"이름","cells":["0","+1",...]}],"note":"읽기 어려웠던 점(없으면 빈 문자열)"}`;
  const model = env.SCAN_MODEL || '@cf/mistralai/mistral-small-3.1-24b-instruct';
  let out;
  try {
    out = await env.AI.run(model, { messages: [{ role: 'user', content: [{ type: 'text', text: prompt }, { type: 'image_url', image_url: { url: img } }] }], max_tokens: 1800, temperature: 0 });
  } catch (e) { return J(h, { error: 'ai', detail: String(e).slice(0, 200) }, 502) }
  const txt = typeof out === 'string' ? out : (out.response && typeof out.response === 'object' ? JSON.stringify(out.response) : (out.response || (out.choices && out.choices[0] && out.choices[0].message && out.choices[0].message.content) || ''));
  const m = String(txt).match(/\{[\s\S]*\}/);
  let j = null; try { j = JSON.parse(m ? m[0] : txt) } catch (e) {}
  if (!j || !Array.isArray(j.players)) return J(h, { error: 'read', raw: String(txt).slice(0, 400) }, 422);
  // 계산은 여기서: 상대값(0, +1, -1 …)이면 파를 더해 타수로
  const ipar = (Array.isArray(j.pars) ? j.pars : []).map(x => parseInt(x, 10) || 0);
  const parOf = i => (ipar.length >= 9 && ipar[i] >= 3 && ipar[i] <= 6) ? ipar[i] : (pars[i] || 4);
  const rows = j.players.slice(0, 8).map(p => ({ name: clip(String(p.name || ''), 16), cells: (Array.isArray(p.cells) ? p.cells : Array.isArray(p.scores) ? p.scores : []).slice(0, 36).map(c => String(c == null ? '' : c).trim()) }));
  const all = rows.flatMap(r => r.cells).filter(c => c !== ''), nums = all.map(c => c.replace(/[^0-9+\-]/g, '')).filter(c => /^[+-]?\d+$/.test(c));
  const rel = all.some(c => /^[+-]\d/.test(c)) || (nums.length > 4 && nums.filter(c => +c === 0).length >= 1 && nums.every(c => +c <= 4));
  const val = (c, i) => { if (/^[●○◯]$/.test(c)) return parOf(i) + (c === '●' ? 0 : 0); const t = c.replace(/[^0-9+\-]/g, ''); if (!/^[+-]?\d+$/.test(t)) return 0; const v = rel ? parOf(i) + parseInt(t, 10) : parseInt(t, 10); return v >= 1 && v <= 15 ? v : 0 };
  const players = rows.map(r => ({ name: r.name, scores: r.cells.map(val) })).filter(p => p.scores.some(v => v));
  return J(h, { ok: true, players, note: clip(String(j.note || ''), 120) });
}

// ---------- 말로 입력 도우미: 폰이 못 알아들은 문장을 AI가 선수 이름에 맞춰 풀어 줌 ----------
async function voice(req, env, h) {
  if (!env.AI) return J(h, { error: 'off' }, 503);
  if (req.method !== 'POST') return J(h, { error: 'post only' }, 405);
  const o = req.headers.get('Origin') || '';
  if (!(env.ALLOWED_ORIGINS || '').split(',').map(s => s.trim()).includes(o)) return J(h, { error: 'origin' }, 403);
  let b = {}; try { b = await req.json() } catch (e) {}
  const alts = (Array.isArray(b.alts) ? b.alts : [b.text]).map(x => clip(String(x || ''), 200)).filter(Boolean).slice(0, 4);
  const pl = (Array.isArray(b.players) ? b.players : []).slice(0, 8).map(p => ({ n: clip(String(p.n || ''), 16), al: clip(String(p.al || ''), 40) }));
  const par = Math.max(3, Math.min(6, +b.par || 4)), me = clip(String(b.me || ''), 16);
  if (!alts.length || !pl.length) return J(h, { error: 'empty' }, 400);
  const day = 'voicen:' + new Date().toISOString().slice(0, 10), n = +(await env.MEDIA.get(day) || 0);
  if (n >= (+env.VOICE_DAY_MAX || 3000)) return J(h, { error: 'limit' }, 429);
  await env.MEDIA.put(day, String(n + 1), { expirationTtl: 172800 });
  const prompt = `골프 라운드 중 한국어 음성 인식 결과다. 받아쓰기가 틀렸을 수 있다(비슷한 발음, 띄어쓰기, 호칭 오인식).
이 홀은 파${par}. 선수 명단: ${pl.map(p => p.n + (p.al ? '(부르는 이름: ' + p.al + ')' : '')).join(', ')}.${me ? ` "나/저/내가"는 ${me}.` : ''}
받아쓰기 후보(앞이 가장 그럴듯함):
${alts.map((a, i) => (i + 1) + '. ' + a).join('\n')}
말은 "이름 점수, 이름 점수, …" 순서로 이어진다. 점수 말(버디·파·보기·더블·트리플·이글·양파·숫자) 바로 앞에 나온 이름이 그 점수의 주인이다.
받아쓰기 속 이름은 명단 이름과 소리가 비슷하면 그 선수다(성·받침·모음이 조금 달라도 됨). 예: "홈 프로"·"오프로"·"홍프로" → 홍푸로, "김프로" → 김프러, "썬프로"·"선프로" → 성프로, "종은" → 이종은.
같은 사람을 두 번 쓰지 말고, 점수 말마다 가장 비슷한 다른 선수를 골라라.
버디=파-1, 파=파, 보기=파+1, 더블=파+2, 트리플=파+3, 이글=파-2, 양파=파×2, 숫자는 타수.
"나머지 파/모두 파"는 말하지 않은 선수에게 파. 명단에 없는 이름은 만들지 마라.
JSON만 출력: {"scores":{"선수이름":타수}}`;
  let out;
  const VM = { l: '@cf/meta/llama-3.3-70b-instruct-fp8-fast', m: '@cf/mistralai/mistral-small-3.1-24b-instruct' };
  try { out = await env.AI.run(VM[b.m] || env.VOICE_MODEL || VM.l, { messages: [{ role: 'user', content: prompt }], max_tokens: 200, temperature: 0 }) }
  catch (e) { return J(h, { error: 'ai' }, 502) }
  const txt = typeof out === 'string' ? out : (out.response && typeof out.response === 'object' ? JSON.stringify(out.response) : (out.response || ''));
  const m = String(txt).match(/\{[\s\S]*\}/); let j = null; try { j = JSON.parse(m ? m[0] : txt) } catch (e) {}
  const sc = {}; const names = new Set(pl.map(p => p.n));
  if (j && j.scores && typeof j.scores === 'object') for (const [k, v] of Object.entries(j.scores)) { const x = Math.round(+v); if (names.has(k) && x >= 1 && x <= 15) sc[k] = x }
  return J(h, { ok: true, scores: sc });
}
