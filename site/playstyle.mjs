// Spielstil aus Daten: feste Regeln und Schwellen auf Prozenträngen gegen dieselbe Position (bzw. alle Teams).
// Jede Aussage nennt den Wert, auf dem sie beruht. Begriffe wie im Glossar (site/data/glossary.json).
const mins = v => { const m = /PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?/.exec(v || ''); return m ? (+m[1] || 0) * 60 + (+m[2] || 0) + (+m[3] || 0) / 60 : 0; };
const pct = (vals, v, dir = 1) => { if (v == null || !vals.length) return null; let lo = 0, eq = 0; for (const x of vals) { if (Math.abs(x - v) < 1e-9) eq++; else if ((v - x) * dir > 0) lo++; } return 100 * (lo + .5 * eq) / vals.length; };
const f1 = v => (Math.round(v * 10) / 10).toLocaleString('de-DE');
const p0 = v => Math.round(v * 100) + ' %';
const GROUP = { LW: 'W', RW: 'W', LB: 'B', CB: 'B', RB: 'B', P: 'P', G: 'G' };

function fieldValues(s) {
  const g = s.games || 0; if (!g) return null;
  const fg = s.fieldGoalsScored ?? ((s.goalsScored || 0) - (s.sevenMetreGoalsScored || 0));
  const wing = s.wingGoalsScored || 0, back = (s.nineMetreGoalsScored || 0) + (s.backCourtGoalsScored || 0), fb = s.fastBreakGoalsScored || 0, piv = s.pivotGoalsScored || 0;
  const tf = s.technicalFaults || 0, acts = (s.shots || 0) + (s.assists || 0) + tf;
  return {
    games: g, goals: (s.goalsScored || 0) / g, assists: (s.assists || 0) / g, shots: (s.shots || 0) / g,
    quote: (s.shots || 0) >= 15 ? s.shootingAccuracy : null,
    backShare: fg >= 12 ? back / fg : null, wingShare: fg >= 12 ? wing / fg : null, fbShare: fg >= 12 ? fb / fg : null,
    nearShare: fg >= 12 ? Math.max(0, fg - wing - back - fb) / fg : null, pivShare: fg >= 12 ? piv / fg : null,
    sevenShare: (s.goalsScored || 0) >= 12 ? (s.sevenMetreGoalsScored || 0) / s.goalsScored : null, seven: s.sevenMetreGoalsScored || 0,
    fb: fb / g, def: ((s.steals || 0) + (s.blocks || 0)) / g, steals: (s.steals || 0) / g, blocks: (s.blocks || 0) / g,
    tfRate: acts >= 20 ? tf / acts : null, susp: (s.twoMinuteSuspensions || 0) / g,
    poss: mins(s.timeBallPossession) > 0 ? mins(s.timeBallPossession) / g : null,
    dist: s.distanceTotal ? s.distanceTotal / g : null,
  };
}

// Prozentränge eines Spielers gegen seine Positionsgruppe (mind. 5 Einsätze)
function fieldPercentiles(D, row) {
  const pos = Object.fromEntries(D.roster.map(r => [r.team + '|' + r.player, r.position]));
  const grp = GROUP[row.position];
  const pool = D.field.filter(r => (r.stats?.games || 0) >= 5 && GROUP[pos[r.team + '|' + r.player]] === grp).map(r => fieldValues(r.stats)).filter(Boolean);
  const me = fieldValues(row.stats); if (!me) return null;
  const P = {};
  for (const k of Object.keys(me)) { const dir = ['tfRate', 'susp'].includes(k) ? -1 : 1; P[k] = me[k] == null ? null : pct(pool.map(x => x[k]).filter(v => v != null), me[k], dir); }
  return { v: me, p: P, n: pool.length };
}

export function playerStyle(D, row, extra = {}) {
  if (!row?.stats || (row.stats.games || 0) < 5) return null;
  if (row.position === 'G') return keeperStyle(D, row);
  const r = fieldPercentiles(D, row); if (!r) return null;
  const { v, p } = r, tags = [], lines = [], plus = [], minus = [];
  const hi = (k, t = 80) => p[k] != null && p[k] >= t, lo = (k, t = 25) => p[k] != null && p[k] <= t;
  const grp = GROUP[row.position], bt = extra.breakthroughGoals;
  // Abschlussprofil
  if (grp === 'B' && hi('backShare', 75) && v.backShare >= .3) { tags.push('Distanzwerfer'); lines.push(`Viele Tore aus der Distanz: ${p0(v.backShare)} seiner Feldtore fallen aus 9 m oder weiter.`); }
  if (grp === 'B' && hi('nearShare', 75)) { tags.push('Sucht die Tiefe'); lines.push(`Sucht die Tiefe: ${p0(v.nearShare)} seiner Feldtore fallen aus der Nahwurfzone${bt ? `, davon ${bt} nach Durchbruch` : ''}.`); }
  if (hi('assists', 75) && lo('goals', 40)) { tags.push('Spielgestalter'); lines.push(`Spielgestalter mit geringer eigener Torgefahr: ${f1(v.assists)} Assists, aber nur ${f1(v.goals)} Tore pro Spiel. Hinweis für Gegner: Die Abwehr kann gegen ihn eher kompakt stehen.`); }
  else if (hi('assists', 75) && hi('goals', 75)) { tags.push('Doppelte Gefahr'); lines.push(`Torgefährlicher Vorbereiter: ${f1(v.goals)} Tore und ${f1(v.assists)} Assists pro Spiel, beides im oberen Viertel seiner Position.`); }
  else if (hi('goals', 80) && lo('assists', 40)) { tags.push('Vollstrecker'); lines.push(`Vollstrecker: ${f1(v.goals)} Tore pro Spiel, Vorlagen sind eher selten (${f1(v.assists)} pro Spiel).`); }
  if (hi('quote', 80) && (p.shots ?? 0) >= 40) { tags.push('Effizient'); lines.push(`Sehr effizient: ${f1(v.quote)} % Wurfquote bei ${f1(v.shots)} Würfen pro Spiel.`); }
  else if (hi('shots', 80) && lo('quote', 30)) { tags.push('Volumenwerfer'); lines.push(`Viele Würfe (${f1(v.shots)} pro Spiel), aber unterdurchschnittliche Quote (${f1(v.quote)} %).`); }
  if (grp === 'W' && hi('fb', 75)) { tags.push('Tempospiel'); lines.push(`Stark im Umschaltspiel: ${f1(v.fb)} Gegenstoßtore pro Spiel.`); }
  if (grp === 'W' && hi('nearShare', 80)) { tags.push('Läuft ein'); lines.push(`Viele Tore aus der Mitte statt vom Flügel (${p0(v.nearShare)} der Feldtore): Indiz für Einlaufen oder Übergänge.`); }
  if (grp === 'P' && hi('assists', 80)) { tags.push('Kreis als Vorbereiter'); lines.push(`Ungewöhnlich viele Vorlagen für einen Kreisläufer (${f1(v.assists)} pro Spiel).`); }
  if (v.sevenShare != null && v.sevenShare >= .25 && v.seven >= 10) { tags.push('7-m-Schütze'); lines.push(`Siebenmeterschütze: ${p0(v.sevenShare)} seiner Tore per Siebenmeter.`); }
  if (grp === 'B' && hi('poss', 80)) { tags.push('Viel am Ball'); lines.push(`Viel Ballbesitz: Im Schnitt ${f1(v.poss)} Minuten pro Spiel am Ball.`); }
  // Abwehr und Risiko
  if (hi('def', 80)) { tags.push('Abwehrstark'); lines.push(`Auffällig in der Abwehr: ${f1(v.def)} Blocks und Ballgewinne pro Spiel.`); }
  if (hi('tfRate', 80)) { tags.push('Ballsicher'); plus.push(`kaum technische Fehler (${f1(100 * v.tfRate)} % der Ballaktionen)`); }
  else if (lo('tfRate', 20)) { tags.push('Fehleranfällig'); minus.push(`viele technische Fehler (${f1(100 * v.tfRate)} % der Ballaktionen)`); }
  if (lo('susp', 15)) { minus.push(`häufige Zeitstrafen (${f1(v.susp)} pro Spiel)`); }
  // Stärken und Schwächen allgemein
  const LBL = { goals: 'Tore', assists: 'Assists', quote: 'Wurfquote', fb: 'Gegenstoßtore', def: 'Abwehraktionen', shots: 'Wurfvolumen' };
  for (const k of Object.keys(LBL)) { if (hi(k, 85) && !plus.some(x => x.startsWith(LBL[k]))) plus.push(`${LBL[k]} (besser als ${Math.round(p[k])} %)`); if (lo(k, 15) && !minus.some(x => x.startsWith(LBL[k]))) minus.push(`${LBL[k]} (besser als nur ${Math.round(p[k])} %)`); }
  return { tags, lines, plus: plus.slice(0, 4), minus: minus.slice(0, 3), n: r.n, basis: 'Vergleich mit derselben Positionsgruppe der laufenden Saison, mind. 5 Einsätze.' };
}

function keeperStyle(D, row) {
  const pos = Object.fromEntries(D.roster.map(r => [r.team + '|' + r.player, r.position]));
  const pool = D.keeper.filter(r => (r.stats?.games || 0) >= 5 && pos[r.team + '|' + r.player] === 'G').map(r => r.stats);
  const s = row.stats, tags = [], lines = [], plus = [], minus = [];
  const K = { svq: 'goalKeeperSaveAccuracy', wing: 'goalKeeperWingSaveAccuracy', piv: 'goalKeeperPivotSaveAccuracy', nine: 'goalKeeperNineMetreSaveAccuracy', fb: 'goalKeeperFastBreakSaveAccuracy', m7: 'goalKeeperSevenMetreSaveAccuracy' };
  const P = {}; for (const [k, f] of Object.entries(K)) P[k] = s[f] == null ? null : pct(pool.map(x => x[f]).filter(v => v != null), s[f]);
  const near = [P.wing, P.piv, P.fb].filter(v => v != null), nearP = near.length ? near.reduce((a, b) => a + b, 0) / near.length : null;
  if (P.nine != null && P.nine >= 75) { tags.push('Stark gegen Fernwürfe'); lines.push(`Stark gegen Würfe aus der Distanz: ${f1(s[K.nine])} % gehalten.`); }
  if (nearP != null && nearP >= 70) { tags.push('Stark im Nahbereich'); lines.push(`Stark gegen Nahwürfe (Außen, Kreis, Gegenstoß), im Schnitt besser als ${Math.round(nearP)} % der Torhüter: Indiz für gutes Winkelverkürzen.`); }
  if (nearP != null && nearP <= 30) minus.push('Nahwürfe (Außen, Kreis, Gegenstoß)');
  if (P.nine != null && P.nine <= 25) minus.push(`Fernwürfe (${f1(s[K.nine])} % gehalten)`);
  if (P.m7 != null && P.m7 >= 80 && (s.goalKeeperSevenMetreShotsSaved || 0) >= 4) { tags.push('7-m-Killer'); lines.push(`Stark im 7-m-Duell: ${f1(s[K.m7])} % der Siebenmeter gehalten.`); }
  if (P.svq != null && P.svq >= 80) plus.push(`Paradenquote ${f1(s[K.svq])} % (besser als ${Math.round(P.svq)} %)`);
  if (P.svq != null && P.svq <= 20) minus.push(`Paradenquote ${f1(s[K.svq])} %`);
  return { tags, lines, plus, minus, n: pool.length, basis: 'Vergleich mit allen Torhütern der laufenden Saison, mind. 5 Einsätze.' };
}

export function teamStyle(D, teamId) {
  const T = D.team.filter(r => (r.stats?.games || 0) >= 3);
  const val = s => { const fg = s.fieldGoalsScored || 1, g = s.games || 1; return {
    back: ((s.nineMetreGoalsScored || 0) + (s.backCourtGoalsScored || 0)) / fg, wing: (s.wingGoalsScored || 0) / fg, piv: (s.pivotGoalsScored || 0) / fg,
    fb: (s.fastBreakGoalsScored || 0) / fg, goals: (s.goalsScored || 0) / g, quote: s.shootingAccuracy, def: ((s.steals || 0) + (s.blocks || 0)) / g,
    svq: s.goalKeeperSaveAccuracy, ga: (s.goalKeeperGoalsAgainst || 0) / g, tf: (s.technicalFaults || 0) / g }; };
  const me = T.find(r => r.team === teamId); if (!me) return null;
  const all = T.map(r => val(r.stats)), v = val(me.stats), P = {};
  for (const k of Object.keys(v)) P[k] = pct(all.map(x => x[k]).filter(x => x != null), v[k], ['ga', 'tf'].includes(k) ? -1 : 1);
  const avg = k => all.reduce((a, x) => a + x[k], 0) / all.length;
  const tags = [], lines = [], plus = [], minus = [];
  const share = (k, label, tag) => { if (P[k] >= 80) { tags.push(tag); lines.push(`${label}: ${p0(v[k])} der Feldtore (Ligaschnitt ${p0(avg(k))}).`); } };
  share('back', 'Viele Tore aus dem Rückraum', 'Rückraum-Team'); share('piv', 'Viel über den Kreis', 'Kreis-Team'); share('wing', 'Viel über die Außen', 'Spiel in die Breite'); share('fb', 'Tempospiel mit vielen Gegenstoßtoren', 'Tempospiel');
  if (P.def >= 80) { tags.push('Aktive Abwehr'); lines.push(`Aktive Abwehr: ${f1(v.def)} Blocks und Ballgewinne pro Spiel.`); }
  if (P.svq >= 80) plus.push(`Torhüter: ${f1(v.svq)} % Paradenquote`); if (P.svq <= 20) minus.push(`Torhüter: nur ${f1(v.svq)} % Paradenquote`);
  if (P.quote >= 80) plus.push(`Wurfquote ${f1(v.quote)} %`); if (P.quote <= 20) minus.push(`Wurfquote ${f1(v.quote)} %`);
  if (P.tf >= 80) plus.push(`wenige technische Fehler (${f1(v.tf)} pro Spiel)`); if (P.tf <= 20) minus.push(`viele technische Fehler (${f1(v.tf)} pro Spiel)`);
  if (P.ga >= 80) plus.push(`wenige Gegentore (${f1(v.ga)} pro Spiel)`); if (P.ga <= 20) minus.push(`viele Gegentore (${f1(v.ga)} pro Spiel)`);
  return { tags, lines, plus, minus, n: T.length, basis: 'Vergleich mit allen Teams der laufenden Saison.' };
}

export function styleHTML(st, esc, title = 'Spielstil') {
  if (!st) return '';
  const empty = !st.tags.length && !st.lines.length && !st.plus.length && !st.minus.length;
  return `<section class="profile-section playstyle"><div class="section-heading"><h2>${esc(title)}</h2><span>aus den Daten abgeleitet</span></div>
  ${st.tags.length ? `<div class="ps-tags">${st.tags.map(t => `<a class="ps-tag" href="./?league=scout#glossar">${esc(t)}</a>`).join('')}</div>` : ''}
  ${st.lines.length ? `<ul class="ps-lines">${st.lines.map(l => `<li>${esc(l)}</li>`).join('')}</ul>` : ''}
  ${st.plus.length || st.minus.length ? `<div class="ps-pm">${st.plus.length ? `<div><b>Stärken</b><span>${esc(st.plus.join(' · '))}</span></div>` : ''}${st.minus.length ? `<div><b>Schwächen / Risiken</b><span>${esc(st.minus.join(' · '))}</span></div>` : ''}</div>` : ''}
  ${empty ? '<p class="ps-note">Ausgeglichenes Profil ohne auffällige Ausschläge gegenüber der Positionsgruppe.</p>' : ''}
  <p class="ps-note">${esc(st.basis)} Regelbasiert, kein Video. Begriffe im Glossar.</p></section>`;
}
