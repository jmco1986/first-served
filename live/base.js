// The slower base data (draw, results, order of play), same rules and same shape as scripts/fetch.py, so the app can use either.
export const nm = s => s.replace(/æ/g, 'ae').replace(/Æ/g, 'Ae').replace(/ø/g, 'o').replace(/Ø/g, 'O').replace(/ß/g, 'ss').replace(/đ/g, 'd').replace(/ł/g, 'l').normalize('NFKD').replace(/[^\x00-\x7f]/g, '').toLowerCase().replace(/[^a-z]/g, '');
export function makeCanon(NAMES, seed = []) {
  const SUR = new Map(), UNK = {}; for (const n of seed) if (n) UNK[nm(n)] = UNK[nm(n)] || n; // a name keeps the spelling it first had
  for (const full of new Set(Object.values(NAMES))) { const p = full.split(/\s+/); for (let i = 1; i < p.length; i++) { const k = nm(p.slice(i).join(' ')) + '|' + nm(p[0]).slice(0, 1); if (!SUR.has(k)) SUR.set(k, new Set()); SUR.get(k).add(full); } }
  return n => {
    if (!n) return n;
    n = n.replace(/\s*\((?:tennis|tennis player|born \d{4})\)\s*$/, '').trim();
    const k = nm(n); if (NAMES[k]) return NAMES[k];
    const p = n.split(/\s+/);
    if (p.length >= 2) {
      const r = nm([...p.slice(1), p[0]].join(' ')); if (NAMES[r]) return NAMES[r];
      for (let i = 1; i < p.length; i++) { const h = SUR.get(nm(p.slice(i).join(' ')) + '|' + nm(p[0]).slice(0, 1)); if (h && h.size === 1) return [...h][0]; }
    }
    return UNK[k] = UNK[k] || n;
  };
}
const team = v => {
  v = v.trim(); const won = v.includes("'''"), m = v.match(/\[\[([^\]|]+)(?:\|[^\]]*)?\]\]/);
  let name = m ? m[1].trim() : (v.replace(/\{\{[^}]*\}\}/g, '').replaceAll("'''", '').trim() || null);
  if (name && ['bye', ''].includes(name.toLowerCase())) name = null;
  const cc = v.match(/\{\{\s*flag(?:icon|athlete)?\s*\|\s*([A-Z]{3})/);
  return [name, won, cc ? cc[1] : null];
};
const score = v => { const m = v.replace(/<sup>(\d+)<\/sup>/g, '($1)').replaceAll("'''", '').trim().match(/^(\d+)(?:\((\d+)\))?/); return m ? [+m[1], m[2] ? +m[2] : null] : null; };
export function brackets(text) {
  const out = []; let i = 0;
  for (;;) {
    const m = /\{\{\s*(\d+TeamBracket[^|\n]*)/.exec(text.slice(i)); if (!m) return out;
    const s = i + m.index; let d = 0, j = s;
    while (j < text.length) { if (text.startsWith('{{', j)) { d++; j += 2; continue; } if (text.startsWith('}}', j)) { d--; j += 2; if (!d) break; continue; } j++; }
    const b = text.slice(s + 2, j - 2), parts = []; let dd = 0, st = 0;
    for (let k = 0; k < b.length;) { const t = b.substr(k, 2); if (t === '{{' || t === '[[') { dd++; k += 2; continue; } if (t === '}}' || t === ']]') { dd--; k += 2; continue; } if (b[k] === '|' && !dd) { parts.push(b.slice(st, k)); st = k + 1; } k++; }
    parts.push(b.slice(st));
    const P = {}; for (const p of parts.slice(1)) { const e = p.indexOf('='); if (e >= 0) P[p.slice(0, e).trim()] = p.slice(e + 1).trim(); }
    out.push([parts[0].trim(), P]); i = j;
  }
}
export function draw(text, canon) {
  const B = brackets(text), fin = B.filter(b => b[0].startsWith('8TeamBracket')), sec = B.filter(b => b[0].startsWith('16TeamBracket'));
  if (sec.length !== 8) return null;
  const g = (P, pre, k, suf = '') => P[pre + String(k).padStart(2, '0') + suf] ?? P[pre + k + suf] ?? '';
  const walk = (P, off, n) => {
    const out = []; let r = 1;
    while (n >= 2) {
      for (let k = 1; k <= n; k += 2) {
        const [na, wa, ca] = team(g(P, `RD${r}-team`, k)), [nb, wb, cb] = team(g(P, `RD${r}-team`, k + 1)), S = [1, 2, 3, 4, 5].map(s => [score(g(P, `RD${r}-score`, k, `-${s}`)), score(g(P, `RD${r}-score`, k + 1, `-${s}`))]).filter(x => x[0] && x[1]), tb = S.map(x => [x[0][1], x[1][1]]);
        out.push({ round: off + r - 1, a: na ? canon(na) : null, b: nb ? canon(nb) : null, w: wa && !wb ? 0 : wb && !wa ? 1 : null, sets: S.map(x => [x[0][0], x[1][0]]), tb: tb.some(t => t[0] || t[1]) ? tb : null, seeds: [g(P, `RD${r}-seed`, k).trim(), g(P, `RD${r}-seed`, k + 1).trim()], cc: [ca, cb] });
      }
      n /= 2; r++;
    }
    return out;
  };
  const lines = []; let res = [];
  for (const [, P] of sec) { const ms = walk(P, 0, 16); for (const m of ms.slice(0, 8)) for (const s of [0, 1]) lines.push({ name: s ? m.b : m.a, seed: m.seeds[s], cc: m.cc[s] }); res = res.concat(ms); }
  if (fin.length) res = res.concat(walk(fin[0][1], 4, 8));
  return { lines, res: res.filter(r => r.a && r.b) };
}
const mel = iso => new Date(new Date(iso).getTime() + 11 * 36e5).toISOString().slice(0, 19) + '+11:00';
// doubles, all three events, from the same scoreboard. Each side is a pair of names with its seed
const EVD = { "Men's Doubles": 'men', "Women's Doubles": 'women', 'Mixed Doubles': 'mixed' };
export function espnDbl(j, canon) {
  const out = [];
  for (const e of j.events || []) {
    if (!(e.name || '').includes('Australian Open')) continue;
    for (const g of e.groupings || []) {
      const ev = EVD[g.grouping?.displayName]; if (!ev) continue;
      for (const c of g.competitions) {
        const cs = [...c.competitors].sort((a, b) => (a.order || 0) - (b.order || 0)), P = cs.map(x => x.roster?.athletes || []); if (cs.length !== 2 || P.some(p => p.length !== 2)) continue;
        const st = c.status.type, A = cs[0].linescores || [], B = cs[1].linescores || [], z = [...Array(Math.min(A.length, B.length)).keys()], tb = z.map(i => [A[i].tiebreak ?? null, B[i].tiebreak ?? null]);
        const cc = a => (/\/([a-z]{3})\.png/.exec(a.flag?.href || '') || ['', ''])[1].toUpperCase();
        out.push({ id: c.id, ev, a: P[0].map(a => canon(a.displayName)), b: P[1].map(a => canon(a.displayName)), cc: P.map(p => p.map(cc)), sd: cs.map(x => x.curatedRank?.current ?? null), court: c.venue?.court || '', start: mel(c.date), timeValid: c.timeValid ?? true, status: { pre: 'next', in: 'live', post: 'done' }[st.state] || 'next', round: c.round?.displayName || '', sets: z.map(i => [Math.trunc(A[i].value || 0), Math.trunc(B[i].value || 0)]), w: cs[0].winner ? 0 : cs[1].winner ? 1 : null, tb: tb.some(t => t[0] || t[1]) ? tb : null });
      }
    }
  }
  return out;
}
// who sits where in a doubles draw, top to bottom
export function ddraw(text, ev, canon) {
  const out = [];
  for (const [name, P] of brackets(text)) {
    if (!name.startsWith('16TeamBracket')) continue;
    for (let k = 1; k <= 16; k++) {
      const v = P[`RD1-team${String(k).padStart(2, '0')}`] ?? P[`RD1-team${k}`] ?? '';
      const n = [...v.matchAll(/\[\[([^\]|]+)(?:\|[^\]]*)?\]\]/g)].map(m => canon(m[1].trim().replace(/\s*\([^)]*\)$/, '')));
      out.push(n.length === 2 ? n : null);
    }
  }
  const want = ev === 'mixed' ? 32 : 64;
  return out.length === want && out.filter(Boolean).length >= want * .8 ? out : null;
}
export function espn(j, tour, canon) {
  const out = [];
  for (const e of j.events || []) {
    if (!(e.name || '').includes('Australian Open')) continue;
    for (const g of e.groupings || []) {
      if (g.grouping?.displayName !== (tour === 'men' ? "Men's Singles" : "Women's Singles")) continue;
      for (const c of g.competitions) {
        const cs = [...c.competitors].sort((a, b) => (a.order || 0) - (b.order || 0)); if (cs.length !== 2) continue;
        const st = c.status.type, A = cs[0].linescores || [], B = cs[1].linescores || [], n = Math.min(A.length, B.length), z = [...Array(n).keys()], tb = z.map(i => [A[i].tiebreak ?? null, B[i].tiebreak ?? null]);
        out.push({ id: c.id, tour, a: canon(cs[0].athlete.displayName), b: canon(cs[1].athlete.displayName), court: c.venue?.court || '', start: mel(c.date), timeValid: c.timeValid ?? true, status: { pre: 'next', in: 'live', post: 'done' }[st.state] || 'next', detail: st.shortDetail || '', round: c.round?.displayName || '', sets: z.map(i => [Math.trunc(A[i].value || 0), Math.trunc(B[i].value || 0)]), w: cs[0].winner ? 0 : cs[1].winner ? 1 : null, tb: tb.some(t => t[0] || t[1]) ? tb : null });
      }
    }
  }
  return out;
}
