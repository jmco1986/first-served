// Turns one AO match-centre payload into a small live row. No guesses: if points and scoreboard disagree, the point score is left out.
const HOW = [['an Ace','A'],['Service Winner','S'],['Double Fault','d'],['Forehand Winner','F'],['Backhand Winner','B'],['Winner','W'],['Forehand Unforced','f'],['Backhand Unforced','b'],['Unforced','u'],['Forced','o']];
const over = (a, b) => (Math.max(a, b) >= 6 && Math.abs(a - b) >= 2) || a === 7 || b === 7;
export const FIN = /^(complete|retir|walk|default|cancel|abandon)/i;
export function parse(c) {
  const T = c.teams || [];
  if (T.length !== 2) return null;
  const pl = T.map(t => (t.players || [{}])[0] || {}), sn = pl.map(p => p.short_name || '');
  const board = [0, 1].map(i => (T[i].score || []).map(v => +v.game || 0)), sets = [];
  for (let i = 0; i < Math.max(board[0].length, board[1].length); i++) sets.push([board[0][i] || 0, board[1][i] || 0]);
  while (sets.length > 1 && !sets[sets.length - 1][0] && !sets[sets.length - 1][1]) sets.pop();
  const state = (c.match_status && c.match_status.name) || c.match_state || '', done = FIN.test(state);
  const w = T.findIndex(t => t.status === 'Winner');
  const S = {}, st0 = {}, st1 = {};
  for (const x of (c.commentary || []).filter(x => x.id).sort((a, b) => a.id < b.id ? -1 : 1)) {
    const [s, g] = x.id.split('-').slice(-3).map(Number);
    if (!s || !g) continue;
    const G = ((S[s] = S[s] || {})[g] = S[s][g] || { v: null, p: '', e: false });
    if (x.type === 'serve') { const i = sn.findIndex(n => n && (x.commentary || '').startsWith(n)); if (i >= 0 && G.v == null) G.v = i; }
    else if (x.winner === 1 || x.winner === 2) {
      G.p += (x.winner - 1) + ((HOW.find(h => (x.commentary || '').includes(h[0])) || [0, 'x'])[1]);
      if (x.is_game_complete) G.e = true;
      if (x.timestamp) { st0[s] = st0[s] || x.timestamp; st1[s] = x.timestamp; }
    }
  }
  const K = Object.keys(S).map(Number).sort((a, b) => a - b), L = K.map(k => Object.keys(S[k]).map(Number).sort((a, b) => a - b).map(g => S[k][g]).filter(G => G.p || G.v != null));
  const won = L.map(G => { const r = [0, 0]; G.forEach(g => { if (g.e) r[+g.p[g.p.length - 2]]++; }); return r; });
  const tb = L.map((G, i) => { const g = G[G.length - 1]; if (!g || !g.e || Math.min(...won[i]) !== 6 || Math.max(...won[i]) !== 7) return null; const r = [0, 0]; for (let j = 0; j < g.p.length; j += 2) r[+g.p[j]]++; return r; });
  // the scoreboard can trail the points by a moment: accept them when they match, or when only the very last game is new
  const same = (a, b) => a && b && a[0] === b[0] && a[1] === b[1];
  let ok = L.length > 0 && L.every((_, i) => i === L.length - 1 || same(won[i], sets[i]));
  if (ok) {
    const i = L.length - 1, b = sets[i] || [0, 0], d = won[i][0] - b[0] + won[i][1] - b[1];
    ok = sets.length <= L.length + 1 && won[i][0] >= b[0] && won[i][1] >= b[1] && d <= 1 && (sets.length <= L.length || (sets[L.length][0] === 0 && sets[L.length][1] === 0));
  }
  const r = { t: pl[0].gender === 'F' || pl[0].gender === 'W' || /^W/.test(c.match_id || '') ? 'women' : 'men', a: pl[0].full_name, b: pl[1].full_name, st: done ? 'done' : 'live', state, s: sets, tb: null, p: null, v: null, w: done && w >= 0 ? w : null, dur: c.duration || null };
  if (!ok) return { r, log: null };
  r.s = won.map(x => x.slice());
  r.tb = tb.some(Boolean) ? tb : null;
  const lastSet = L[L.length - 1], g = lastSet[lastSet.length - 1];
  if (!done) {
    let cur = won[won.length - 1];
    if (g.e) { r.p = [0, 0]; r.v = g.v == null ? null : 1 - g.v; if (over(...cur)) { r.s.push([0, 0]); if (r.tb) r.tb.push(null); } }
    else {
      const P = [0, 0]; for (let j = 0; j < g.p.length; j += 2) P[+g.p[j]]++;
      if (cur[0] === 6 && cur[1] === 6) { r.p = P; const n = P[0] + P[1]; r.v = g.v == null ? null : ((n + 1) >> 1) % 2 ^ g.v; }
      else { r.p = P[0] >= 3 && P[1] >= 3 ? (P[0] === P[1] ? [3, 3] : P[0] > P[1] ? [4, 3] : [3, 4]) : P; r.v = g.v; }
    }
  }
  return { r, log: { s: L.map((G, i) => G.map(x => [x.v, x.p]).filter((x, j) => x[1] || (i === L.length - 1 && j === G.length - 1 && !done))), d: K.map(k => st0[k] ? Math.max(1, Math.round((st1[k] - st0[k]) / 60)) : null) } };
}
