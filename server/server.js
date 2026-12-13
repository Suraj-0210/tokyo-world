// Tokyo World server: serves the Godot web export from ./public and relays multiplayer over /ws.
// Messages (JSON): join {name, avatar, world} -> init {id, players}; move; chat; avatar. The server only relays and checks sizes.
const path = require("path");
const http = require("http");
const express = require("express");
const compression = require("compression");
const { WebSocketServer } = require("ws");

const PORT = process.env.PORT || 3000;
const app = express();
app.use(compression());
app.use((req, res, next) => { res.setHeader("Cross-Origin-Opener-Policy", "same-origin"); res.setHeader("Cross-Origin-Embedder-Policy", "require-corp"); next(); });
app.use(express.static(path.join(__dirname, "public"), { maxAge: "1h", setHeaders: (res, p) => { if (p.endsWith(".html")) res.setHeader("Cache-Control", "no-cache"); } }));
const players = new Map();   // id -> {id, name, avatar, x, y, z, ry, em, car, pc, ws}
app.get("/health", (req, res) => res.json({ ok: true, players: players.size }));

const server = http.createServer(app);
const wss = new WebSocketServer({ server, path: "/ws", maxPayload: 4096 });
let nextId = 1;
const pub = (p) => ({ id: p.id, name: p.name, avatar: p.avatar, x: p.x, y: p.y, z: p.z, ry: p.ry, em: p.em, car: p.car, pc: p.pc });
const send = (ws, m) => { if (ws.readyState === 1) ws.send(JSON.stringify(m)); };
const broadcast = (m, except) => { const s = JSON.stringify(m); for (const p of players.values()) if (p.ws !== except && p.ws.readyState === 1) p.ws.send(s); };
const num = (v, lo, hi) => (typeof v === "number" && isFinite(v) ? Math.max(lo, Math.min(hi, v)) : 0);
const clean = (s, n) => String(s || "").replace(/[\u0000-\u001f]/g, "").trim().slice(0, n);
const cleanAvatar = (a) => { const o = {}; if (a && typeof a === "object") for (const k of ["g", "skin", "hair", "top", "bot", "shoe"]) o[k] = Math.max(0, Math.min(20, a[k] | 0)); return o; };

wss.on("connection", (ws) => {
  let me = null, chatAt = 0;
  ws.on("message", (buf) => {
    let m; try { m = JSON.parse(buf); } catch { return; }
    if (!m || typeof m !== "object") return;
    if (m.t === "join" && !me) {
      me = { id: String(nextId++), name: clean(m.name, 16) || "Player", avatar: cleanAvatar(m.avatar), ws, em: "", car: "", pc: 0 };
      send(ws, { t: "init", id: me.id, players: [...players.values()].map(pub) });
      players.set(me.id, me);
      broadcast({ t: "joined", p: pub(me) }, ws);
      return;
    }
    if (!me) return;
    if (m.t === "move") {
      me.x = num(m.x, -2000, 2000); me.y = num(m.y, -50, 500); me.z = num(m.z, -2000, 2000); me.ry = num(m.ry, -10, 10);
      me.em = clean(m.em, 12); me.car = ["taxi", "kei_van"].includes(m.car) ? m.car : ""; me.pc = num(m.pc, 0, 20) | 0;
      broadcast({ t: "move", id: me.id, x: me.x, y: me.y, z: me.z, ry: me.ry, em: me.em, car: me.car, pc: me.pc }, ws);
    } else if (m.t === "chat") {
      const now = Date.now(); if (now - chatAt < 700) return; chatAt = now;
      const text = clean(m.text, 200); if (text) broadcast({ t: "chat", name: me.name, text });
    } else if (m.t === "avatar") {
      me.avatar = cleanAvatar(m.avatar); broadcast({ t: "avatar", id: me.id, avatar: me.avatar }, ws);
    }
  });
  ws.on("close", () => { if (me) { players.delete(me.id); broadcast({ t: "left", id: me.id }); } });
});
setInterval(() => { for (const c of wss.clients) { if (c.isAlive === false) { c.terminate(); continue; } c.isAlive = false; c.ping(); } }, 30000);
wss.on("connection", (ws) => { ws.isAlive = true; ws.on("pong", () => (ws.isAlive = true)); });
server.listen(PORT, () => console.log("Tokyo World on http://localhost:" + PORT));
