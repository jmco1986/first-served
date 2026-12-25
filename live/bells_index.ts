// First Served match alerts. Called by the database once a minute during play, only when someone is tracking something.
import webpush from "npm:web-push@3.6.7";
import { createClient } from "npm:@supabase/supabase-js@2";
import { bells, wants } from "./bells.js";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const out = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status, headers: { "Content-Type": "application/json" } });
const same = (a: string, b: string) => { if (!a || a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; };

Deno.serve(async (req) => {
  const t0 = Date.now(), { data: s } = await db.from("live_state").select("secret").eq("id", 1).single();
  if (!s || req.method !== "POST" || !same(req.headers.get("x-live-secret") ?? "", s.secret)) return out({ error: "not allowed" }, 401);
  const [{ data: B }, { data: L }, { data: S }, { data: P }] = await Promise.all([
    db.from("live_base").select("doc").eq("id", 2027).maybeSingle(),
    db.from("live_now").select("j").gt("at", new Date(Date.now() - 3 * 36e5).toISOString()),
    db.from("bell_state").select("v").eq("id", 1).maybeSingle(),
    db.from("push_subs").select("endpoint,p256dh,auth,track").not("track", "is", null),
  ]);
  if (!B?.doc || !P?.length) return out({ skipped: true });
  const leads = [...new Set(P.map((p: any) => p.track?.l || 10))] as number[];
  const r = bells({ state: S?.v ?? {}, base: B.doc, live: (L ?? []).map((x: any) => x.j).filter((x: any) => x && x.a && x.b), now: Date.now(), leads });
  // remember first, then send: a hiccup can lose an alert but never repeat one
  const { error } = await db.from("bell_state").upsert({ id: 1, v: r.state, at: new Date().toISOString() });
  if (error) return out({ error: error.message }, 500);
  const jobs = r.out.flatMap((e: any) => P.filter((p: any) => wants(p.track, e)).map((p: any) => [p, e]));
  let sent = 0; const gone = new Set<string>(), fails: Record<string, number> = {};
  if (jobs.length) {
    const { data: c } = await db.from("push_config").select("vapid_public,vapid_private").eq("id", 1).single();
    const vapidDetails = { subject: "https://jmco1986.github.io/first-served/", publicKey: c!.vapid_public, privateKey: c!.vapid_private };
    const one = async ([p, e]: any) => {
      try {
        const q = webpush.generateRequestDetails({ endpoint: p.endpoint, keys: { p256dh: p.p256dh, auth: p.auth } }, JSON.stringify({ title: e.title, body: e.body, url: "./?go=schedule", tag: e.k }), { vapidDetails, TTL: 1800, urgency: "high" });
        const res = await fetch(q.endpoint, { method: "POST", headers: q.headers as Record<string, string>, body: q.body, signal: AbortSignal.timeout(10000) });
        await res.body?.cancel();
        if (res.ok) sent++; else { fails[res.status] = (fails[res.status] ?? 0) + 1; if (res.status === 404 || res.status === 410) gone.add(p.endpoint); }
      } catch (_) { fails.error = (fails.error ?? 0) + 1; }
    };
    for (let i = 0; i < jobs.length; i += 25) await Promise.all(jobs.slice(i, i + 25).map(one));
    if (gone.size) await db.from("push_subs").delete().in("endpoint", [...gone]);
    await db.from("push_log").insert({ topic: "match", title: r.out.slice(0, 3).map((e: any) => e.title).join(" / ").slice(0, 200), sent, fails, removed: gone.size });
  }
  return out({ events: r.out.length, sent, fails, ms: Date.now() - t0 });
});
