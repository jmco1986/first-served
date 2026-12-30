// First Served live scores. Called by the database every 20 seconds, only during play and only while someone has the app open.
// Reads the AO scores feed for the matches on court and saves one small row each.
import { createClient } from "npm:@supabase/supabase-js@2";
import { FIN, parse, stats } from "./parse.js";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const AO = "https://prod-scores-api.ausopen.com";
const UA = { "User-Agent": "FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)" };
const get = async (p: string) => {
  const r = await fetch(AO + p, { headers: UA, signal: AbortSignal.timeout(7000) });
  if (!r.ok) throw new Error(p + " " + r.status);
  return await r.json();
};
const out = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status, headers: { "Content-Type": "application/json" } });
const same = (a: string, b: string) => { if (!a || a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };

// which day of play it is in Melbourne; a night match past midnight belongs to the day before
function day(now = Date.now()) {
  const n = Math.floor((now + 11 * 36e5 - 5 * 36e5) / 864e5), md = Date.UTC(2027, 0, 17) / 864e5, q = Date.UTC(2027, 0, 11) / 864e5;
  return n >= md ? `/year/2027/period/MD/day/${Math.min(15, n - md + 1)}` : `/year/2027/period/Q/day/${Math.max(1, n - q + 1)}`;
}

Deno.serve(async (req) => {
  const { data: s, error } = await db.from("live_state").select("secret").eq("id", 1).single();
  if (error) return out({ error: "config" }, 500);
  if (req.method !== "POST" || !same(req.headers.get("x-live-secret") ?? "", s.secret)) return out({ error: "not allowed" }, 401);
  const t0 = Date.now(), path = day(), M = new Map<string, any>(), errs: string[] = [];
  for (const k of ["schedule", "results"]) {
    try { for (const m of (await get(`${path}/${k}`)).matches ?? []) if (m.match_id) M.set(m.match_id, m); } catch (e) { errs.push(String((e as Error).message)); }
  }
  const { data: had } = await db.from("live_now").select("id,j->>st");
  const was = new Map((had ?? []).map((x: any) => [x.id, x.st]));
  const want: string[] = [];
  for (const [id, m] of M) {
    if (path.includes("/MD/") && !/^(MS|WS|MD|WD|XD)/.test(id)) continue;
    if (!(m.teams ?? []).some((t: any) => t.score?.length)) continue;
    const fin = FIN.test(m.match_status?.name || m.match_state || "");
    if (!fin || was.get(id) === "live") want.push(id);
  }
  want.sort((a, b) => Number(/^.D/.test(a)) - Number(/^.D/.test(b))); // singles first
  const rows: unknown[] = [];
  const one = async (id: string) => {
    try {
      const c = await get("/match-centre/" + id);
      const n = (c.teams ?? []).map((t: any) => (t.players ?? []).length);
      if (n.length !== 2 || n[0] !== n[1] || n[0] < 1 || n[0] > 2) return;
      const p = parse(c);
      if (p) rows.push({ id, j: p.r, log: p.log, stats: stats(c), at: new Date().toISOString() });
    } catch (e) { errs.push(String((e as Error).message)); }
  };
  for (let i = 0; i < Math.min(want.length, 36); i += 6) { if (Date.now() - t0 > 14000) break; await Promise.all(want.slice(i, Math.min(i + 6, 36)).map(one)); }
  if (rows.length) { const { error } = await db.from("live_now").upsert(rows); if (error) errs.push(error.message); }
  const note = JSON.stringify({ path, listed: M.size, onCourt: want.length, saved: rows.length, ms: Date.now() - t0, errs: errs.slice(0, 3) });
  await db.from("live_state").update({ ran: new Date().toISOString(), note }).eq("id", 1);
  return out(JSON.parse(note));
});
