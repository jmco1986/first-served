// First Served draw and order of play. Called by the database every 2 minutes in the windows when they come out.
// Draw: Wikipedia. Order of play: ESPN's public scoreboard. Also keeps a copy of whatever the AO feed shows, untouched.
import { createClient } from "npm:@supabase/supabase-js@2";
import { ddraw, draw, espn, espnDbl, makeCanon } from "./base.js";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const UA = { "User-Agent": "FirstServedBot/1.0 (https://jmco1986.github.io/first-served; personal fan app)" };
const get = async (u: string) => { const r = await fetch(u, { headers: UA, signal: AbortSignal.timeout(12000) }); if (!r.ok) throw new Error(r.status + " " + u.slice(0, 90)); return await r.json(); };
const out = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { "Content-Type": "application/json" } });
const same = (a: string, b: string) => { if (!a || a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };
const D1: Record<number, number> = { 2026: Date.UTC(2026, 0, 18) / 864e5, 2027: Date.UTC(2027, 0, 17) / 864e5 };
const EV = { men: "c495773f-74c9-44aa-bd9f-99fb97119882", women: "8bda53a6-80ad-459d-9b7e-5e7415ca633a" };

Deno.serve(async (req) => {
  const { data: s } = await db.from("live_state").select("secret").eq("id", 1).single();
  if (!s || req.method !== "POST" || !same(req.headers.get("x-live-secret") ?? "", s.secret)) return out({ error: "not allowed" }, 401);
  const q = await req.json().catch(() => ({})), year = q.year ?? 2027, t0 = Date.now(), errs: string[] = [];
  const now = new Date(Date.now() + 11 * 36e5).toISOString().slice(0, 19) + "+11:00", today = Math.floor((Date.now() + 11 * 36e5) / 864e5), d1 = D1[year];
  const { data: had } = await db.from("live_base").select("doc").eq("id", year).maybeSingle();
  const doc: any = had?.doc ? structuredClone(had.doc) : { year, draws: {}, results: [], days: {}, quali: [] };
  const known = [...Object.values(doc.draws).flat().map((x: any) => x.name), ...[...Object.values(doc.days).flat(), ...(doc.quali ?? [])].flatMap((m: any) => [m.a, m.b])];
  const canon = makeCanon(await get("https://jmco1986.github.io/first-served/data/names.json"), known);
  if (q.draw !== false) for (const tour of ["men", "women"]) {
    try {
      const t = `${year} Australian Open \u2013 ${tour === "men" ? "Men" : "Women"}'s singles`;
      const j = await get("https://en.wikipedia.org/w/api.php?" + new URLSearchParams({ action: "parse", page: t, prop: "wikitext", format: "json", formatversion: "2", redirects: "1" }));
      const r = j.error ? null : draw(j.parse.wikitext, canon);
      if (r) { doc.draws[tour] = r.lines; doc.results = [...doc.results.filter((x: any) => x.tour !== tour), ...r.res.map((x: any) => ({ tour, ...x }))]; }
    } catch (e) { errs.push(String((e as Error).message)); }
  }
  if (q.draw !== false) { doc.ddraw = doc.ddraw ?? {}; for (const ev of ["men", "women", "mixed"]) {
    try {
      const t = `${year} Australian Open \u2013 ` + ({ men: "Men's doubles", women: "Women's doubles", mixed: "Mixed doubles" } as any)[ev];
      const j = await get("https://en.wikipedia.org/w/api.php?" + new URLSearchParams({ action: "parse", page: t, prop: "wikitext", format: "json", formatversion: "2", redirects: "1" }));
      const L = j.error ? null : ddraw(j.parse.wikitext, ev, canon); if (L) doc.ddraw[ev] = L;
    } catch (e) { errs.push(String((e as Error).message)); }
  } }
  // yesterday to the day after tomorrow, or the days asked for
  const days: number[] = q.days ?? [today - d1, today - d1 + 1, today - d1 + 2, today - d1 + 3], seen = new Map<string, any>(), sd = new Map<string, any>();
  const jobs = days.flatMap((k) => ["men", "women"].map((t) => [k, t] as [number, string]));
  for (let i = 0; i < jobs.length; i += 4) await Promise.all(jobs.slice(i, i + 4).map(async ([k, t]) => {
    try {
      const day = new Date((d1 + k - 1) * 864e5).toISOString().slice(0, 10).replaceAll("-", "");
      const j = await get(`https://site.api.espn.com/apis/site/v2/sports/tennis/${t === "men" ? "atp" : "wta"}/scoreboard?dates=${day}`);
      for (const m of espn(j, t, canon)) seen.set(m.id, m);
      if (t === "men") for (const m of espnDbl(j, canon)) sd.set(m.id, m);
    } catch (e) { errs.push(String((e as Error).message)); }
  }));
  if (seen.size) {
    const all = new Map<string, any>([...Object.values(doc.days).flat(), ...(doc.quali ?? [])].map((m: any) => [m.id, m]));
    for (const [id, m] of seen) all.set(id, m);
    doc.days = {}; doc.quali = [];
    for (const m of all.values()) {
      if (/qualif/i.test(m.round)) { doc.quali.push(m); continue; }
      const k = Math.floor(Date.parse(m.start.slice(0, 10) + "T00:00:00Z") / 864e5) - d1 + 1;
      if (k >= 1 && k <= 15) (doc.days[k] = doc.days[k] ?? []).push(m);
    }
    const by = (a: any, b: any) => a.start.localeCompare(b.start) || a.court.localeCompare(b.court) || a.id.localeCompare(b.id);
    for (const k in doc.days) doc.days[k].sort(by); doc.quali.sort(by);
  }
  if (sd.size) {
    const all = new Map<string, any>(Object.values(doc.dbl ?? {}).flat().map((m: any) => [m.id, m]));
    for (const [id, m] of sd) all.set(id, m);
    doc.dbl = {};
    for (const m of [...all.values()].sort((a: any, b: any) => a.start.localeCompare(b.start) || a.court.localeCompare(b.court) || a.id.localeCompare(b.id))) {
      const k = Math.floor(Date.parse(m.start.slice(0, 10) + "T00:00:00Z") / 864e5) - d1 + 1;
      if (k >= 1 && k <= 15) (doc.dbl[k] = doc.dbl[k] ?? []).push(m);
    }
  }
  // the AO's own pages, kept as they are the first time they show anything new
  if (year === 2027) for (const p of [`/event/${EV.men}/draws`, `/event/${EV.women}/draws`, ...(today >= d1 - 1 ? [`/year/2027/period/MD/day/${Math.max(1, Math.min(15, today - d1 + 2))}/schedule`] : [`/year/2027/period/Q/day/${Math.max(1, Math.min(4, today - d1 + 8))}/schedule`])]) {
    try { const j = await get("https://prod-scores-api.ausopen.com" + p); if (!j.heading && !j.error) await db.from("live_raw").upsert({ path: p, body: j, at: new Date().toISOString() }); } catch (e) { errs.push(String((e as Error).message)); }
  }
  // a new copy goes to phones when the draw, order of play or a result changes. Points and games in play come from the live feed instead
  const calm = (m: any) => m.status === "live" ? { ...m, sets: 0, tb: 0, detail: 0 } : m;
  const sig = (d: any) => JSON.stringify([d.draws, (d.results ?? []).map((r: any) => r.w == null ? { ...r, sets: 0, tb: 0 } : r), Object.fromEntries(Object.entries(d.days).map(([k, v]: any) => [k, v.map(calm)])), (d.quali ?? []).map(calm), d.ddraw ?? {}, Object.fromEntries(Object.entries(d.dbl ?? {}).map(([k, v]: any) => [k, v.map(calm)]))]), changed = !had || sig(had.doc) !== sig(doc);
  if (changed) { doc.updated = now; const { error } = await db.from("live_base").upsert({ id: year, doc, at: new Date().toISOString() }); if (error) errs.push(error.message); }
  const n = { changed, draws: Object.fromEntries(Object.entries(doc.draws).map(([k, v]: any) => [k, v.filter((x: any) => x.name).length])), results: doc.results.length, days: Object.fromEntries(Object.entries(doc.days).map(([k, v]: any) => [k, v.length])), quali: doc.quali.length, dbl: Object.fromEntries(Object.entries(doc.dbl ?? {}).map(([k, v]: any) => [k, v.length])), ddraw: Object.keys(doc.ddraw ?? {}), ms: Date.now() - t0, errs: errs.slice(0, 4) };
  await db.from("live_state").update({ base_ran: new Date().toISOString(), base_note: JSON.stringify(n) }).eq("id", 1);
  return out(n);
});
