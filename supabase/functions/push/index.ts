// First Served alerts. GET returns the public key phones subscribe with.
// POST (from the database only, checked with a shared secret) sends one alert to everyone following a topic.
import webpush from "npm:web-push@3.6.7";
import { createClient } from "npm:@supabase/supabase-js@2";

const db = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, { auth: { persistSession: false } });
const CORS = { "Access-Control-Allow-Origin": "https://jmco1986.github.io", "Access-Control-Allow-Methods": "GET, OPTIONS", "Access-Control-Allow-Headers": "apikey, authorization, content-type" };
const out = (b: unknown, status = 200) => new Response(JSON.stringify(b), { status, headers: { ...CORS, "Content-Type": "application/json" } });

async function config() {
  const get = async () => {
    const { data, error } = await db.from("push_config").select("secret,vapid_public,vapid_private").eq("id", 1).single();
    if (error) throw error;
    return data;
  };
  let c = await get();
  if (!c.vapid_public) {
    // first run: make the key pair here so the private half never leaves the project
    const k = webpush.generateVAPIDKeys();
    await db.from("push_config").update({ vapid_public: k.publicKey, vapid_private: k.privateKey }).eq("id", 1).is("vapid_public", null);
    c = await get();
  }
  return c;
}
const same = (a: string, b: string) => {
  if (!a || !b || a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
};

Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null, { headers: CORS });
  try {
    const c = await config();
    if (req.method === "GET") return out({ key: c.vapid_public });
    if (req.method !== "POST") return out({ error: "method" }, 405);
    if (!same(req.headers.get("x-push-secret") ?? "", c.secret)) return out({ error: "not allowed" }, 401);
    const { topic, title, body, url, tag } = await req.json();
    if (!topic || !title) return out({ error: "topic and title needed" }, 400);
    const { data: subs, error } = await db.from("push_subs").select("endpoint,p256dh,auth").contains("topics", [topic]);
    if (error) throw error;
    const payload = JSON.stringify({ title, body: body ?? "", url: url ?? "./", tag: tag ?? topic });
    const vapidDetails = { subject: "https://jmco1986.github.io/first-served/", publicKey: c.vapid_public, privateKey: c.vapid_private };
    const gone: string[] = [], fails: Record<string, number> = {};
    let sent = 0;
    const one = async (s: { endpoint: string; p256dh: string; auth: string }) => {
      try {
        const r = webpush.generateRequestDetails({ endpoint: s.endpoint, keys: { p256dh: s.p256dh, auth: s.auth } }, payload, { vapidDetails, TTL: 43200, urgency: "high" });
        const res = await fetch(r.endpoint, { method: "POST", headers: r.headers as Record<string, string>, body: r.body, signal: AbortSignal.timeout(10000) });
        await res.body?.cancel();
        if (res.ok) sent++;
        else {
          fails[res.status] = (fails[res.status] ?? 0) + 1;
          if (res.status === 404 || res.status === 410) gone.push(s.endpoint);
        }
      } catch (_) { fails.error = (fails.error ?? 0) + 1; }
    };
    for (let i = 0; i < subs.length; i += 25) await Promise.all(subs.slice(i, i + 25).map(one));
    if (gone.length) await db.from("push_subs").delete().in("endpoint", gone);
    await db.from("push_log").insert({ topic, title, sent, fails, removed: gone.length });
    return out({ sent, fails, removed: gone.length });
  } catch (e) {
    console.error(e);
    return out({ error: "failed" }, 500);
  }
});
