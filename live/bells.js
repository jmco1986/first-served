// Match alerts: compares what every match looks like now with what it looked like a minute ago, and says who should hear about it.
// Pure logic, no network: state in, state and messages out.
export const nm = s => String(s || '').replace(/[øØ]/g, 'o').replace(/[łŁ]/g, 'l').replace(/[đĐ]/g, 'd').normalize('NFKD').replace(/[^\x00-\x7f]/g, '').toLowerCase().replace(/[^a-z]/g, '');
const tk = s => String(s || '').replace(/[øØ]/g, 'o').replace(/[łŁ]/g, 'l').replace(/[đĐ]/g, 'd').normalize('NFKD').replace(/[\u0300-\u036f]/g, '').toLowerCase().split(/[^a-z]+/).filter(Boolean);
const fit = (a, b) => { const x = tk(a), y = tk(b), [p, q] = x.length <= y.length ? [x, y] : [y, x]; return p.length > 1 && p.every(w => q.includes(w)); };
const FAM = new Set(['Zhang Zhizhen', 'Shang Juncheng', 'Wu Yibing', 'Bu Yunchaokete', 'Zhou Yi']);
export const sur = n => { if (String(n).includes(' / ')) return n.split(' / ').map(sur).join(' / '); const w = String(n).split(' '); return w.length < 2 ? n : FAM.has(n) ? w[0] : w.slice(1).join(' '); };
export const key = (t, a, b) => t + '|' + [nm(a), nm(b)].sort().join('|');
const over = s => { const a = +s[0], b = +s[1]; return Math.max(a, b) >= 6 && Math.abs(a - b) >= 2 || Math.max(a, b) >= 7; };
const flip = (S, f) => (S || []).map(x => f ? [x[1], x[0]] : [x[0], x[1]]);
const tidy = S => { S = S.slice(); while (S.length && !+S[S.length - 1][0] && !+S[S.length - 1][1]) S.pop(); return S; };
const BIG = /^(rod laver|margaret court|john cain)/i;
const place = c => c ? `${c}, ${BIG.test(c) ? '9Now' : 'Stan Sport'}` : '';
const round = r => { const m = /^Round (\d)/i.exec(r || ''); return m ? ` in Round ${m[1]}` : /quarter/i.test(r) ? ' in the Quarter Final' : /semi/i.test(r) ? ' in the Semi Final' : /^final$/i.test(r) ? ' to win the title' : ''; };
const two = m => /-d$/.test(m.tour);
export function bells({ state, base, live, now, leads }) {
  const st = { ...(state || {}) }, out = [], dbl = Object.values(base.dbl || {}).flat().filter(m => m.court && m.timeValid !== false).map(m => ({ ...m, tour: m.ev + '-d', a: m.a.join(' / '), b: m.b.join(' / '), sets: m.sets?.[2] && Math.max(...m.sets[2]) === 1 && m.tb?.[2] ? [m.sets[0], m.sets[1], m.tb[2]] : m.sets })), all = [...Object.values(base.days || {}).flat(), ...(base.quali || []), ...dbl];
  // only matches from 20 hours ago to 20 hours ahead matter
  const near = all.filter(m => Math.abs(Date.parse(m.start) - now) < 20 * 36e5), look = new Map();
  for (const m of near) {
    const k = key(m.tour, m.a, m.b), r = (live || []).find(x => x.t === m.tour && (fit(x.a, m.a) && fit(x.b, m.b) || fit(x.a, m.b) && fit(x.b, m.a))), f = r && !fit(r.a, m.a);
    const s = r ? r.st : m.status, S = r ? flip(r.s, f) : (m.sets || []), w = r && r.w != null ? (f ? 1 - r.w : r.w) : m.status === 'done' ? m.w : null;
    look.set(k, { m, s: s === 'done' && w == null ? 'live' : s, S: tidy(S), w });
  }
  // order on each court, for "up next"
  const courts = {}; for (const [k, x] of look) (courts[x.m.start.slice(0, 10) + x.m.court] ||= []).push([k, x]);
  const prevOn = {}, first = new Set(); for (const c of Object.values(courts)) { c.sort((a, b) => a[1].m.start.localeCompare(b[1].m.start)); c.forEach(([k], i) => i ? prevOn[k] = c[i - 1][0] : first.add(k)); }
  const cap = s => s[0].toUpperCase() + s.slice(1), say = (k, x, t, title, body, lead) => out.push({ k, t, lead, title: cap(title), body: cap(body), tour: x.m.tour, a: x.m.a, b: x.m.b });
  for (const [k, x] of look) {
    const { m, s, S, w } = x, A = sur(m.a), B = sur(m.b), vs = `${A} vs ${B}`, done = S.filter(over).length, p = st[k], prevDone = prevOn[k] ? look.get(prevOn[k]).s === 'done' : false;
    if (!p) { st[k] = { s, n: done, c: m.court || '', up: prevDone, pre: s === 'next' ? [] : leads, at: now }; continue; }
    const q = { ...p, at: now };
    if (s === 'next') {
      if (p.c && m.court && p.c !== m.court) say(k, x, 'c', `${vs} has moved`, `Now on ${place(m.court)}`);
      if (first.has(k) && m.timeValid !== false) { const mins = (Date.parse(m.start) - now) / 6e4; for (const l of leads) if (mins <= l && !q.pre.includes(l)) { q.pre = [...q.pre, l]; if (mins > Math.min(l - 6, l / 2)) say(k, x, 'b', `${vs} ${l >= 60 ? 'in an hour' : `in ${l} ${l === 1 ? 'minute' : 'minutes'}`}`, place(m.court), l); } }
      if (prevDone && !p.up) { q.up = true; say(k, x, 'b', `Up next: ${vs}`, place(m.court)); }
    }
    if (m.court) q.c = m.court;
    if (p.s === 'next' && s === 'live' && S.reduce((t, g) => t + +g[0] + +g[1], 0) <= 4) say(k, x, 's', `On court: ${vs}`, place(m.court));
    const need = m.tour === 'men' && !/qualif/i.test(m.round) ? 3 : 2, won = [0, 1].some(i => S.filter(g => over(g) && +g[i] > +g[1 - i]).length >= need);
    if (s === 'live' && done > p.n && !won) {
      const z = S.filter(over), g = z[z.length - 1], i = g[0] > g[1] ? 0 : 1, wn = [z.filter(y => y[0] > y[1]).length, z.filter(y => y[1] > y[0]).length], L = wn[0] > wn[1] ? A : B;
      say(k, x, 't', `Set ${z.length} to ${i ? B : A}, ${g[i]}–${g[1 - i]}`, wn[0] === wn[1] ? `${vs} is ${wn[0] === 1 ? 'one set' : 'two sets'} all` : `${L} ${two(m) ? 'lead' : 'leads'} ${L === A ? B : A} ${Math.max(...wn)}–${Math.min(...wn)} in sets`);
    }
    if (s === 'done' && p.s !== 'done') {
      const W = w ? B : A, L = w ? A : B, G = S.map(g => w ? [g[1], g[0]] : g), full = G.filter(g => over(g) && +g[0] > +g[1]).length >= need;
      if (!G.length) say(k, x, 'r', `${W} ${two(m) ? 'are' : 'is'} through`, `Walkover. ${L} ${two(m) ? 'are' : 'is'} out`);
      else say(k, x, 'r', `${W} beat ${L}`, G.map(g => g[0] + '–' + g[1]).join(' ') + (full ? round(m.round) : `. ${L} retired`));
    }
    q.s = p.s === 'done' ? 'done' : s; q.n = Math.max(p.n, done); st[k] = q;
  }
  for (const k in st) if (now - (st[k].at || 0) > 30 * 36e5) delete st[k];
  return { state: st, out };
}
// who hears it: a match they track with that switch on, or a player they follow (start and result)
export function wants(track, e) {
  if (!track) return false;
  if (e.lead != null && e.lead !== (track.l || 10)) return false;
  if ('sr'.includes(e.t) && (track.p || []).some(n => [e.a, e.b].some(t => String(t).split(' / ').some(x => nm(x) === nm(n))))) return true;
  return (track.m || []).some(x => key(x[0], x[1], x[2]) === e.k && String(x[3]).includes(e.t));
}
