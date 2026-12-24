// Teamanalyse im Teamprofil: Zeiträume vergleichen (Saisons, Trainerwechsel), Wurfbild, Abwehr, Spielphasen,
// Vorlagennetz der Gegentore und Torschützen. Daten: data/team-analysis.json (scripts/team_analysis.py).
let DATA = null, loading = null;
const st = { a: null, b: null, tab: 'kern' };
const de = (v, d = 1) => v == null ? '–' : Number(v).toFixed(d).replace('.', ',').replace('-', '−');
const sg = v => (v > 0.05 ? '+' : v < -0.05 ? '−' : '±') + Math.abs(v).toFixed(1).replace('.', ',');
const POS = { LW: 'LA', LB: 'RL', CB: 'RM', RB: 'RR', RW: 'RA', P: 'KM' };
const POSL = { LW: 'Linksaußen', LB: 'Rückraum links', CB: 'Rückraum Mitte', RB: 'Rückraum rechts', RW: 'Rechtsaußen', P: 'Kreisläufer' };
// [Schlüssel, Bezeichnung, Nachkommastellen, Einheit, Richtung: 1 = hoch gut, -1 = niedrig gut, 0 = Stil]
const SECTIONS = {
  kern: ['Ergebnisse', [['pts', 'Punkte pro Spiel', 2, '', 1], ['diff', 'Tordifferenz pro Spiel', 1, '', 1], ['gf', 'Tore pro Spiel', 1, '', 1], ['ga', 'Gegentore pro Spiel', 1, '', -1],
    ['q', 'Wurfquote', 1, ' %', 1], ['oq', 'Wurfquote der Gegner', 1, ' %', -1], ['svq', 'Paradenquote', 1, ' %', 1], ['tf', 'Technische Fehler pro Spiel', 1, '', -1],
    ['st', 'Ballgewinne pro Spiel', 1, '', 1], ['otf', 'Technische Fehler der Gegner', 1, '', 1], ['bl', 'Wurfblocks pro Spiel', 1, '', 1], ['su', 'Zeitstrafen pro Spiel', 1, '', -1], ['closePts', 'Punkte in knappen Spielen (≤ 2 Tore)', 2, '', 1]]],
  angriff: ['Angriff: woher die Tore kommen', [['sh_sixMetre', 'Anteil Torraumlinie*', 0, ' %', 0], ['q_sixMetre', 'Quote Torraumlinie*', 0, ' %', 1], ['sh_pivot', 'Anteil Kreis', 0, ' %', 0], ['q_pivot', 'Quote Kreis', 0, ' %', 1],
    ['sh_wing', 'Anteil Außen', 0, ' %', 0], ['q_wing', 'Quote Außen', 0, ' %', 1], ['sh_nineMetre', 'Anteil Distanzwurf (9 m)', 0, ' %', 0], ['q_nineMetre', 'Quote Distanzwurf (9 m)', 0, ' %', 1],
    ['fb', 'Gegenstoßtore pro Spiel', 1, '', 1], ['m7', 'Siebenmetertore pro Spiel', 1, '', 1], ['m7q', 'Siebenmeterquote', 0, ' %', 1], ['astShare', 'Tore mit erfasstem Assist', 0, ' %', 0]]],
  abwehr: ['Abwehr: woher die Gegentore kommen', [['osh_sixMetre', 'Anteil Torraumlinie*', 0, ' %', 0], ['oq_sixMetre', 'Gegner-Quote Torraumlinie*', 0, ' %', -1], ['osh_pivot', 'Anteil Kreis', 0, ' %', 0], ['oq_pivot', 'Gegner-Quote Kreis', 0, ' %', -1],
    ['osh_wing', 'Anteil Außen', 0, ' %', 0], ['oq_wing', 'Gegner-Quote Außen', 0, ' %', -1], ['osh_nineMetre', 'Anteil Distanzwurf (9 m)', 0, ' %', 0], ['oq_nineMetre', 'Gegner-Quote Distanz (9 m)', 0, ' %', -1],
    ['ofb', 'Gegenstoß-Gegentore pro Spiel', 1, '', -1], ['om7', 'Siebenmeter gegen pro Spiel', 1, '', -1],
    ...Object.entries(POSL).map(([k, l]) => ['gav_' + k, 'Gegentore von ' + l, 0, ' %', 0])]],
  phasen: ['Spielphasen: Tordifferenz pro Spiel', [0, 1, 2, 3, 4, 5].map(k => ['ph' + k, `Minute ${k * 10}–${k * 10 + 10}`, 1, '', 1])],
};
const TABS = [['kern', 'Ergebnisse'], ['angriff', 'Angriff'], ['abwehr', 'Abwehr'], ['phasen', 'Phasen'], ['netz', 'Vorlagennetz'], ['tore', 'Torschützen']];
function col(r, n, dir) {
  if (!dir || !r) return ['transparent', 'inherit', 'var(--line,#ddd)'];
  const g = dir > 0 ? r : n + 1 - r, s = ((n + 1) / 2 - g) / ((n - 1) / 2), a = Math.min(1, Math.abs(s) * 1.35) ** .6;
  const base = [236, 236, 232], end = s > 0 ? [6, 120, 50] : [170, 18, 38], c = base.map((x, i) => Math.round(x + (end[i] - x) * a));
  return [`rgb(${c})`, a > .62 ? '#fff' : '#0a0a0a', 'transparent'];
}
const chip = (p, k, dir) => { const r = p.rk[k]; if (!r) return ''; const [bg, fg, bd] = col(r, p.n, dir); return `<span class="ta-rk" style="background:${bg};color:${fg};border-color:${bd}" title="Ligarang im selben Zeitraum">${r}.</span>`; };
function table(A, B, rows) {
  return `<table class="ta-table"><thead><tr><th></th><th>${A.label}<small>${A.games} Spiele</small></th>${B ? `<th>${B.label}<small>${B.games} Spiele</small></th><th>Δ</th>` : ''}</tr></thead><tbody>${rows.map(([k, l, d, u, dir]) => {
    const a = A.v[k], b = B?.v[k];
    const dl = a != null && b != null ? a - b : null, good = dl == null || !dir ? '' : (dl * dir > 0 ? 'ta-up' : dl * dir < 0 ? 'ta-down' : '');
    return `<tr><td class="ta-lab">${l}</td><td><b>${de(a, d)}${a != null ? u : ''}</b>${chip(A, k, dir)}</td>${B ? `<td>${de(b, d)}${b != null ? u : ''}${chip(B, k, dir)}</td><td class="${good}">${dl == null ? '–' : (dl > 0 ? '+' : dl < 0 ? '−' : '±') + de(Math.abs(dl), d)}</td>` : ''}</tr>`;
  }).join('')}</tbody></table>`;
}
const XY = { LW: [70, 330], LB: [150, 110], CB: [300, 70], RB: [450, 110], RW: [530, 330], P: [300, 270] };
function network(P) {
  const e = P.edges.filter(x => x[2] >= .4 && x[0] !== x[1]);
  let svg = `<svg viewBox="0 0 600 420" class="ta-net" role="img" aria-label="Vorlagennetz der Gegentore"><rect x="1" y="1" width="598" height="418" rx="16" fill="var(--ta-court,#f3f5f1)"/><path d="M130 419 Q140 260 300 252 T470 419" fill="none" stroke="#9aa39a" stroke-width="2"/><path d="M60 419 Q80 170 300 160 T540 419" fill="none" stroke="#b8bfb8" stroke-width="1.5" stroke-dasharray="7 7"/><rect x="255" y="410" width="90" height="10" fill="#555"/>`;
  for (const [a, b, v, l] of e) {
    const [x1, y1] = XY[a], [x2, y2] = XY[b], dx = x2 - x1, dy = y2 - y1, L = Math.hypot(dx, dy), ux = dx / L, uy = dy / L;
    const sx = x1 + ux * 40, sy = y1 + uy * 40, ex = x2 - ux * 46, ey = y2 - uy * 46, mx = (sx + ex) / 2 - uy * 20, my = (sy + ey) / 2 + ux * 20;
    const r = (v - l) / Math.max(l, .15), c = r > .25 ? '#c0392b' : r < -.25 ? '#1f8546' : '#8a8f8a';
    svg += `<path d="M${sx} ${sy} Q${mx} ${my} ${ex} ${ey}" fill="none" stroke="${c}" stroke-width="${2 + v * 6}" stroke-linecap="round" opacity=".9"/><circle cx="${ex}" cy="${ey}" r="${3 + v * 2}" fill="${c}"/>`;
    svg += `<g><rect x="${mx - 22}" y="${my - 12}" width="44" height="24" rx="7" fill="#fff" stroke="${c}"/><text x="${mx}" y="${my + 5}" text-anchor="middle" font-size="14" font-weight="800" fill="#111">${de(v)}</text></g>`;
  }
  for (const [k, [x, y]] of Object.entries(XY)) {
    const v = P.v['gav_' + k] * P.v.ga / 100, l = P.lg['gav_' + k] * P.lg.ga / 100, r = (v - l) / Math.max(l, .5);
    const c = r > .15 ? '#c0392b' : r < -.15 ? '#1f8546' : '#555';
    svg += `<g><circle cx="${x}" cy="${y}" r="34" fill="#fff" stroke="${c}" stroke-width="3"/><text x="${x}" y="${y - 3}" text-anchor="middle" font-size="16" font-weight="900" fill="#111">${POS[k]}</text><text x="${x}" y="${y + 15}" text-anchor="middle" font-size="12" fill="${c}">${de(v)} GT</text></g>`;
  }
  svg += '</svg>';
  const list = P.edges.filter(x => x[0] !== x[1]).slice(0, 6).map(([a, b, v, l]) => `<li><b>${POS[a]} → ${POS[b]}</b>: ${de(v)} pro Spiel <span class="${v - l > .15 ? 'ta-down' : v - l < -.15 ? 'ta-up' : ''}">(Liga ${de(l)})</span></li>`).join('');
  return `${svg}<ul class="ta-list">${list}</ul><p class="ta-note">Gegentore, bei denen die HBL eine Vorlage erfasst hat (${de(P.assistGA)} pro Spiel, Liga ${de(P.assistGAlg)}). Pfeil: Position des Passgebers → Position des Torschützen (laut Kader des Gegners), Zahl = pro Spiel, ab 0,4. Rot = mehr als im Ligaschnitt, Grün = weniger. Kreise: Gegentore von dieser Position pro Spiel. Die HBL erfasst Vorlagen nur bei etwa jedem dritten Tor.</p>`;
}
function scorers(A, B) {
  const card = P => `<div class="ta-sc"><b>${P.label}</b>${P.scorers.slice(0, 6).map(([n, g, s]) => `<div><span>${n.split(' ').slice(-1)[0]}</span><span>${g} Tore · ${de(s, 0)} %</span></div>`).join('')}<small>Top 3: ${de(P.scorers.slice(0, 3).reduce((a, x) => a + x[2], 0), 0)} % der Tore</small></div>`;
  return `<div class="ta-scs">${card(A)}${B ? card(B) : ''}</div>`;
}
export function teamAnalysisHTML(teamId) {
  if (!DATA) return '<section class="profile-section ta" data-ta-root data-team="' + teamId + '"><div class="section-heading"><h2>Teamanalyse</h2><span>wird geladen …</span></div></section>';
  const P = DATA.teams?.[teamId]; if (!P?.length) return '';
  if (!P.some(p => p.label === st.a)) { st.a = P.at(-1).label; st.b = P.length > 1 ? P.at(-2).label : ''; }
  const A = P.find(p => p.label === st.a), B = P.find(p => p.label === st.b) || null;
  const opt = (sel, none) => (none ? `<option value="" ${!sel ? 'selected' : ''}>kein Vergleich</option>` : '') + P.map(p => `<option ${p.label === sel ? 'selected' : ''}>${p.label}</option>`).join('');
  let body;
  if (st.tab === 'netz') body = network(A) + (B ? `<details class="ta-more"><summary>Vergleich: ${B.label}</summary>${network(B)}</details>` : '');
  else if (st.tab === 'tore') body = scorers(A, B);
  else { const [t, rows] = SECTIONS[st.tab]; body = table(A, B, rows) + (st.tab === 'angriff' || st.tab === 'abwehr' ? '<p class="ta-note">*Torraumlinie: Würfe aus 6 m inkl. Durchbruch, ohne Kreisläufer-Abschlüsse. Anteile sind Stil, keine Wertung (grauer Rang: 1 = höchster Anteil der Liga).</p>' : ''); }
  return `<section class="profile-section ta" data-ta-root data-team="${teamId}"><div class="section-heading"><h2>Teamanalyse</h2><span>Zeiträume im Vergleich</span></div>
  <div class="ta-ctl"><label>Zeitraum<select data-ta="a">${opt(st.a)}</select></label><label>Vergleich mit<select data-ta="b">${opt(st.b, true)}</select></label></div>
  <div class="ta-tabs" role="tablist">${TABS.map(([k, l]) => `<button type="button" role="tab" aria-selected="${st.tab === k}" data-ta-tab="${k}">${l}</button>`).join('')}</div>
  ${body}<p class="ta-note">Ligarang im jeweiligen Zeitraum, über dieselben Spieltage für alle Teams. Grün = gut, Rot = schwach. Quelle: HBL-Spielberichte, Stand ${DATA.stand}.</p></section>`;
}
export function bindTeamAnalysis(root, rerender) {
  const box = root.querySelector('[data-ta-root]'); if (!box) return;
  const redraw = () => { box.outerHTML = teamAnalysisHTML(box.dataset.team); bindTeamAnalysis(root, rerender); };
  if (!DATA) { loading ??= fetch('data/team-analysis.json').then(r => r.ok ? r.json() : null).catch(() => null); loading.then(d => { DATA = d || { teams: {} }; if (root.contains(box)) redraw(); }); return; }
  box.querySelectorAll('[data-ta]').forEach(s => s.onchange = () => { st[s.dataset.ta] = s.value; redraw(); });
  box.querySelectorAll('[data-ta-tab]').forEach(b => b.onclick = () => { st.tab = b.dataset.taTab; redraw(); });
}
