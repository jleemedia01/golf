// 골프콩 API — 라운드 실시간 공유(방 = Durable Object), 사진·영상 공유와 라운드 앨범
import { DurableObject } from 'cloudflare:workers';

// ---------- 방: 점수·선수 메시지 기록 + 실시간 전달(WebSocket) ----------
export class Room extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.sql = ctx.storage.sql;
    this.sql.exec('CREATE TABLE IF NOT EXISTS ops (s INTEGER PRIMARY KEY AUTOINCREMENT, o TEXT NOT NULL, t INTEGER NOT NULL)');
  }
  last() { const r = this.sql.exec('SELECT MAX(s) AS m FROM ops').toArray()[0]; return (r && r.m) || 0; }
  async fetch(req) {
    const u = new URL(req.url);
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
    'Access-Control-Allow-Headers': 'Content-Type,X-Meta,Range',
    'Access-Control-Expose-Headers': 'Content-Range,Accept-Ranges,Content-Length',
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
      if (p[0] !== 'api') return J(h, { ok: true, name: 'golfkong-api', rooms: true });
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
        const m = { id, k: ct.startsWith('video') ? 'v' : 'p', ct, sz: body.byteLength, h: Math.max(0, Math.min(99, meta.h | 0)),
          by: clip(meta.by, 24), who: clip(meta.who, 24), w: meta.w | 0, hh: meta.hh | 0, d: +meta.d || 0, th: clip(meta.th, 24), t: Date.now() };
        await env.MEDIA.put(`f:${rk}:${id}`, body, { metadata: { ct, size: body.byteLength } });
        if (meta.thumb) return J(h, { ok: true, item: { id, thumb: 1 } });  // 동영상 미리보기 그림: 목록에는 안 넣음
        await env.MEDIA.put(`m:${rk}:${id}`, '', { metadata: m });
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
