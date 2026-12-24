// Spielstil aus Daten. Feste Regeln und Schwellen auf Prozenträngen gegen dieselbe Positionsgruppe.
// Tags sind ausschließlich Begriffe aus dem Glossar (site/data/glossary.json); jede Aussage nennt ihren Wert.
// Quellen: HBL-Saisonstatistik (D.field/D.keeper/D.team), Sportradar-Spielverläufe (D.timeline: Wurfarten je Tor,
// Durchbrüche, herausgeholte Siebenmeter) und HBL-Crunch-Time (D.crunch).
const mins = v => { const m = /PT(?:(\d+)H)?(?:(\d+)M)?(?:([\d.]+)S)?/.exec(v || ''); return m ? (+m[1] || 0) * 60 + (+m[2] || 0) + (+m[3] || 0) / 60 : 0; };
const rank = (vals, v, dir = 1) => { if (v == null || !vals.length) return null; let lo = 0, eq = 0; for (const x of vals) { if (Math.abs(x - v) < 1e-9) eq++; else if ((v - x) * dir > 0) lo++; } return 100 * (lo + .5 * eq) / vals.length; };
const f1 = v => (Math.round(v * 10) / 10).toLocaleString('de-DE');
const f2 = v => (Math.round(v * 100) / 100).toLocaleString('de-DE');
const pc = v => Math.round(v * 100) + ' %';
const GROUP = { LW: 'W', RW: 'W', LB: 'B', CB: 'B', RB: 'B', P: 'P', G: 'G' };
const GNAME = { W: 'Außenspieler', B: 'Rückraumspieler', P: 'Kreisläufer', G: 'Torhüter' };
const LOWER = new Set(['tfRate', 'susp']); // kleiner ist besser

// Alle Werte eines Feldspielers. Wurfarten, Durchbrüche und Siebenmeter aus den Spielverläufen (nur Spiele mit Spielbericht).
function values(D, row) {
  const s = row.stats || {}, g = s.games || 0; if (!g) return null;
  const T = D.timeline, sr = T?.playerMap?.[row.player], tid = T?.teamMap?.[row.team], tl = sr ? T.players?.[sr] : null;
  const tg = tl?.games || 0, gt = tl && !Array.isArray(tl.goalTypes) ? tl.goalTypes || {} : {};
  const bt = T?.breakthroughs?.players?.[tid + '|' + sr]?.season;
  const fieldTl = ['breakthrough', 'six', 'nine', 'back', 'wing', 'pivot', 'fast', 'free', 'unknown'].reduce((a, k) => a + (gt[k] || 0), 0);
  const share = k => fieldTl >= 12 ? (gt[k] || 0) / fieldTl : null;
  const tf = s.technicalFaults || 0, acts = (s.shots || 0) + (s.assists || 0) + tf;
  const cr = D.crunch?.find(c => c.dc_id === row.player && c.team?.dc_id === row.team)?.crunchtime;
  return {
    goals: (s.goalsScored || 0) / g, assists: (s.assists || 0) / g, shots: (s.shots || 0) / g,
    quote: (s.shots || 0) >= 15 ? s.shootingAccuracy : null,
    btGoals: tg >= 4 && bt ? bt.goals / tg : null, btQuote: bt?.attempts >= 8 ? 100 * bt.goals / bt.attempts : null,
    btShare: share('breakthrough'), distShare: fieldTl >= 12 ? ((gt.nine || 0) + (gt.back || 0)) / fieldTl : null,
    sixShare: share('six'), pivShare: share('pivot'), fastShare: share('fast'),
    pen7: tg >= 4 ? (tl.penaltiesWon || 0) / tg : null,
    sevenShare: (s.goalsScored || 0) >= 12 ? (s.sevenMetreGoalsScored || 0) / s.goalsScored : null,
    fb: (s.fastBreakGoalsScored || 0) / g, steals: (s.steals || 0) / g, blocks: (s.blocks || 0) / g,
    tfRate: acts >= 20 ? tf / acts : null, susp: (s.twoMinuteSuspensions || 0) / g,
    poss: mins(s.timeBallPossession) > 0 ? mins(s.timeBallPossession) / g : null,
    crunch: cr && (cr.matchdays || 0) >= 3 ? cr.avg : null,
    raw: { bt, pen: tl?.penaltiesWon || 0, tg, seven: s.sevenMetreGoalsScored || 0, gt, fieldTl },
  };
}

function percentiles(D, row) {
  const pos = Object.fromEntries(D.roster.map(r => [r.team + '|' + r.player, r.position]));
  const grp = GROUP[row.position];
  const pool = D.field.filter(r => (r.stats?.games || 0) >= 5 && GROUP[pos[r.team + '|' + r.player]] === grp)
    .map(r => values(D, { ...r, position: pos[r.team + '|' + r.player] })).filter(Boolean);
  const v = values(D, row); if (!v) return null;
  const p = {};
  for (const k of Object.keys(v)) if (k !== 'raw') p[k] = v[k] == null ? null : rank(pool.map(x => x[k]).filter(x => x != null), v[k], LOWER.has(k) ? -1 : 1);
  return { v, p, n: pool.length, grp };
}

const besser = p => p >= 99.5 ? 'bester Wert der Gruppe' : `besser als ${Math.round(p)} %`;
const TYPE = { breakthrough: 'Durchbruch', six: 'von der Torraumlinie', nine: 'Distanzwurf (9 m)', back: 'Distanzwurf (Rückraum, weiter als 9 m)', wing: 'von Außen', pivot: 'vom Kreis', fast: 'Gegenstoß' };


// Rolle nach Spielzeit: Anteil an den möglichen Minuten des Teams und Rang im eigenen Team auf derselben Position.
export function playingRole(D, row) {
  if (D.meta?.hasMinutes === false) return null;
  const s = row?.stats || {}, total = mins(s.timeOnPlayingField); if (!total || !s.games) return null;
  const tg = D.team?.find(t => t.team === row.team)?.stats?.games || 0; if (!tg) return null;
  const pos = row.position, src = pos === 'G' ? D.keeper : D.field;
  const posOf = Object.fromEntries(D.roster.map(r => [r.team + '|' + r.player, r.position]));
  const mates = src.filter(r => r.team === row.team && posOf[r.team + '|' + r.player] === pos).map(r => ({ id: r.player, m: mins(r.stats?.timeOnPlayingField) })).sort((a, b) => b.m - a.m);
  const teamRank = mates.findIndex(x => x.id === row.player) + 1 || null;
  const share = total / (tg * 60), perGame = total / s.games;
  const app = perGame / 60; // Anteil an 60 Minuten je Einsatz: Fehlspiele (Verletzung) drücken die Rolle nicht
  const role = app >= .55 || (teamRank === 1 && app >= .45) ? 'Stammspieler' : app >= .25 ? 'Rotationsspieler' : 'Ergänzungsspieler';
  return { total, perGame, share, app, games: s.games, teamGames: tg, teamRank, nPos: mates.length, role };
}

export function playerStyle(D, row) {
  if (!row?.stats || (row.stats.games || 0) < 5) return null;
  if (row.position === 'G') return keeperStyle(D, row);
  if (!GROUP[row.position]) return null;
  const r = percentiles(D, row); if (!r) return null;
  const { v, p, grp } = r, R = v.raw, G = GNAME[grp];
  const tags = [], lines = [], plus = [], minus = [];
  const hi = (k, t) => p[k] != null && p[k] >= t, lo = (k, t) => p[k] != null && p[k] <= t;
  const tag = t => { if (!tags.includes(t)) tags.push(t); };
  roleLine(D, row, tag, lines);

  // Abschlussprofil (Wurfarten aus den Spielverläufen): immer, sobald genug Feldtore erfasst sind
  if (R.fieldTl >= 12) {
    const top = Object.entries(TYPE).map(([k, l]) => [l, (R.gt[k] || 0) / R.fieldTl]).filter(x => x[1] >= .15).sort((a, b) => b[1] - a[1]).slice(0, 3);
    if (top.length) lines.push(`Woher seine Feldtore kommen (${R.fieldTl} erfasst): ${top.map(([l, x]) => `${l} ${pc(x)}`).join(', ')}.`);
  }
  else if (R.tg) lines.push(`Zu wenige Feldtore für ein Wurfprofil: ${R.fieldTl} in ${R.tg} Spielen mit Spielbericht, ${f1(v.shots)} Würfe pro Spiel.`);
  const deep = (hi('btGoals', 70) && v.btGoals >= .6) || (v.btShare != null && v.btShare >= .4 && R.bt?.goals >= 8);
  const draws = hi('pen7', 75) && R.pen >= 5;
  if (deep) { tag('Durchbruch'); tag('Breite / Tiefe');
    const btTxt = R.bt ? ` (${R.bt.goals} von ${R.bt.attempts} Versuchen verwandelt)` : '';
    lines.push(v.btGoals != null && p.btGoals >= 70
      ? `Attackiert häufig die Tiefe: ${f1(v.btGoals)} Tore nach Durchbruch pro Spiel${btTxt}, ${p.btGoals >= 99.5 ? 'Bestwert aller ' + G : besser(p.btGoals) + ' der ' + G}.`
      : `Sucht vor allem die Tiefe: ${pc(v.btShare)} seiner Feldtore fallen nach Durchbruch${btTxt}.`); }
  if (draws && grp === 'P') { tag('Siebenmeter'); lines.push(`Holt am Kreis viele Siebenmeter heraus: ${R.pen} in ${R.tg} Spielen mit Spielbericht (${f2(v.pen7)} pro Spiel, ${besser(p.pen7)}).`); }
  else if (draws) { tag('1-gegen-1'); tag('Siebenmeter'); lines.push(`Holt viele Siebenmeter heraus: ${R.pen} in ${R.tg} Spielen mit Spielbericht (${f2(v.pen7)} pro Spiel, ${besser(p.pen7)}). Ein Hinweis auf viel Druck im 1-gegen-1.`); }
  if (grp === 'B' && v.distShare != null && (v.distShare >= .4 || (v.distShare >= .3 && hi('distShare', 70)))) { tag('Distanzwurf'); lines.push(`Viele Tore aus der Distanz: ${pc(v.distShare)} seiner Feldtore aus 9 m oder weiter (${besser(p.distShare)}).`); }
  if (grp === 'W' && hi('fb', 75)) { tag('Gegenstoß'); lines.push(`Stark im Umschalten: ${f1(v.fb)} Gegenstoßtore pro Spiel (${besser(p.fb)}).`); }
  if (grp === 'W' && v.sixShare != null && (v.sixShare + (v.pivShare || 0)) >= .25 && (hi('sixShare', 85) || hi('pivShare', 85))) { tag('Einlaufen'); lines.push(`Viele Tore aus der Mitte statt vom Flügel (${pc(v.sixShare + (v.pivShare || 0))} der Feldtore), ein Indiz für Einlaufen oder Übergänge.`); }
  if (grp === 'P' && hi('fastShare', 85) && v.fastShare >= .15) { tag('Gegenstoß'); lines.push(`Ungewöhnlich viele Gegenstoßtore für einen Kreisläufer (${pc(v.fastShare)} seiner Feldtore).`); }

  if (grp === 'W' && v.quote != null && (hi('quote', 80) || lo('quote', 20))) lines.push(`${hi('quote', 80) ? 'Sicherer' : 'Unsicherer'} Abschluss: ${f1(v.quote)} % Wurfquote (${besser(p.quote)} der Außenspieler).`);
  if (grp === 'P' && hi('goals', 75)) { tag('Anspiel an den Kreis'); lines.push(`Torgefährlich am Kreis: ${f1(v.goals)} Tore pro Spiel (${besser(p.goals)} der Kreisläufer)${v.quote != null ? `, Wurfquote ${f1(v.quote)} %` : ''}.`); }
  // Rolle im Angriff: Tore und Vorlagen
  if (grp === 'B' && hi('assists', 75)) {
    tag(row.position === 'CB' ? 'Spielmacher' : 'Assist');
    if (lo('goals', 40) && !deep && !draws) lines.push(`Bereitet viel vor (${f1(v.assists)} Assists pro Spiel, ${besser(p.assists)}), schließt aber selten selbst ab (${f1(v.goals)} Tore pro Spiel).`);
    else if (hi('goals', 70)) lines.push(`Bereitet vor und trifft selbst: ${f1(v.assists)} Assists (${besser(p.assists)}) und ${f1(v.goals)} Tore pro Spiel (${besser(p.goals)}).`);
    else lines.push(`Viele Vorlagen: ${f1(v.assists)} Assists pro Spiel (${besser(p.assists)}).`);
  } else if (grp !== 'B' && hi('assists', 85) && v.assists >= .5) { tag('Assist'); lines.push(`Für einen ${grp === 'P' ? 'Kreisläufer' : 'Außenspieler'} ungewöhnlich viele Vorlagen: ${f1(v.assists)} pro Spiel (${besser(p.assists)}).`); }
  if (hi('goals', 80) && lo('assists', 40)) lines.push(`Torschütze mit wenig Vorlagen: ${f1(v.goals)} Tore, aber nur ${f1(v.assists)} Assists pro Spiel.`);
  if (grp === 'B' && hi('poss', 80)) lines.push(`Viel am Ball: im Schnitt ${f1(v.poss)} Minuten Ballbesitz pro Spiel (${besser(p.poss)}).`);
  if (v.sevenShare != null && v.sevenShare >= .25 && R.seven >= 10) { tag('Siebenmeter'); lines.push(`Siebenmeterschütze: ${R.seven} Tore per Siebenmeter, ${pc(v.sevenShare)} seiner Tore.`); }

  // Abwehr
  if (hi('steals', 85) && v.steals >= .5) { tag('Ballgewinn'); lines.push(`Viele Ballgewinne: ${f2(v.steals)} pro Spiel (${besser(p.steals)}).`); }
  if (hi('blocks', 85) && v.blocks >= .3) { tag('Wurfblock'); lines.push(`Viele Wurfblocks: ${f2(v.blocks)} pro Spiel (${besser(p.blocks)}).`); }

  // Stärken und Schwächen: alle Kennzahlen gegen die Positionsgruppe
  const M = [['goals', 'Tore pro Spiel', f1], ['assists', 'Assists pro Spiel', f1], ['quote', 'Wurfquote', x => f1(x) + ' %'],
    ['btGoals', 'Tore nach Durchbruch pro Spiel', f1], ['btQuote', 'Quote nach Durchbruch', x => f1(x) + ' %'], ['pen7', 'herausgeholte Siebenmeter pro Spiel', f2],
    ['fb', 'Gegenstoßtore pro Spiel', f1], ['crunch', 'Crunch Time', f1], ['steals', 'Ballgewinne pro Spiel', f2], ['blocks', 'Wurfblocks pro Spiel', f2],
    ['tfRate', 'technische Fehler je Ballaktion', x => f1(100 * x) + ' %'], ['susp', 'Zeitstrafen pro Spiel', f2]];
  const ranked = M.filter(([k]) => p[k] != null);
  const MINV = { blocks: .3, steals: .4, fb: .5, assists: .5, btGoals: .5, pen7: .3 };
  for (const [k, l, f] of ranked.filter(([k]) => p[k] >= 85 && (MINV[k] == null || v[k] >= MINV[k])).sort((a, b) => p[b[0]] - p[a[0]]).slice(0, 5)) plus.push(`${l}: ${f(v[k])} (${besser(p[k])})`);
  for (const [k, l, f] of ranked.filter(([k]) => p[k] <= 15).sort((a, b) => p[a[0]] - p[b[0]]).slice(0, 3)) minus.push(`${l}: ${f(v[k])} (${besser(p[k])})`);
  return { tags, lines, plus, minus, n: r.n,
    basis: `Vergleich mit allen ${G}n der laufenden Saison (mind. 5 Einsätze). Wurfarten, Durchbrüche und herausgeholte Siebenmeter aus ${R.tg} Spielen mit Spielbericht.` };
}

const POSN = { LW: 'Linksaußen', RW: 'Rechtsaußen', LB: 'Rückraum links', CB: 'Rückraum Mitte', RB: 'Rückraum rechts', P: 'Kreisläufer', G: 'Torhüter' };
function roleLine(D, row, tag, lines) {
  const R = playingRole(D, row); if (!R) return;
  tag(R.role);
  const rk = R.teamRank && R.nPos > 1 ? ` Im Team Nr. ${R.teamRank} von ${R.nPos} auf ${POSN[row.position] || 'seiner Position'} nach Spielzeit.` : '';
  const miss = R.teamGames - R.games >= 2 ? ` Eingesetzt in ${R.games} von ${R.teamGames} Teamspielen, insgesamt ${pc(R.share)} der möglichen Spielzeit.` : ` Insgesamt ${pc(R.share)} der möglichen Spielzeit.`;
  lines.push(`${R.role}: Ø ${Math.round(R.perGame)} Minuten pro Einsatz (${Math.round(R.total)} Minuten gesamt).${miss}${rk}`);
}

function keeperStyle(D, row) {
  const pos = Object.fromEntries(D.roster.map(r => [r.team + '|' + r.player, r.position]));
  const pool = D.keeper.filter(r => (r.stats?.games || 0) >= 5 && pos[r.team + '|' + r.player] === 'G').map(r => r.stats);
  const s = row.stats, tags = [], lines = [], plus = [], minus = [];
  roleLine(D, row, t => { if (!tags.includes(t)) tags.push(t); }, lines);
  const K = { svq: ['goalKeeperSaveAccuracy', 'Paradenquote gesamt'], nine: ['goalKeeperNineMetreSaveAccuracy', 'Paradenquote gegen Distanzwürfe (9 m)'], back: ['goalKeeperBackCourtSaveAccuracy', 'Paradenquote gegen Distanzwürfe (weiter als 9 m)'],
    wing: ['goalKeeperWingSaveAccuracy', 'Paradenquote gegen Würfe von Außen'], piv: ['goalKeeperPivotSaveAccuracy', 'Paradenquote gegen Würfe vom Kreis'], fb: ['goalKeeperFastBreakSaveAccuracy', 'Paradenquote gegen Gegenstöße'], m7: ['goalKeeperSevenMetreSaveAccuracy', 'Paradenquote im 7-m-Duell'] };
  const SV = { svq: 'goalKeeperShotsSaved', nine: 'goalKeeperNineMetreShotsSaved', back: 'goalKeeperBackCourtShotsSaved', wing: 'goalKeeperWingShotsSaved', piv: 'goalKeeperPivotShotsSaved', fb: 'goalKeeperFastBreakShotsSaved', m7: 'goalKeeperSevenMetreShotsSaved' };
  const faced = (st, k) => { const a = st[K[k][0]], sv = st[SV[k]] || 0; return a > 0 ? sv / (a / 100) : (sv ? Infinity : 0); };
  const MIN = k => k === 'm7' ? 10 : k === 'svq' ? 60 : 25;
  const P = {}; for (const [k, [f]] of Object.entries(K)) P[k] = s[f] == null || faced(s, k) < MIN(k) ? null : rank(pool.filter(x => faced(x, k) >= MIN(k)).map(x => x[f]).filter(v => v != null), s[f]);
  if (P.svq != null) lines.push(`Paradenquote gesamt: ${f1(s.goalKeeperSaveAccuracy)} % (${besser(P.svq)} der Torhüter).`);
  const near = ['wing', 'piv', 'fb'].map(k => P[k]).filter(v => v != null), nearP = near.length >= 2 ? near.reduce((a, b) => a + b, 0) / near.length : null;
  if (nearP != null && nearP >= 70) { tags.push('Winkel verkürzen'); lines.push(`Stark gegen Würfe aus kurzer Distanz (von Außen, vom Kreis, Gegenstoß): im Schnitt ${besser(nearP)} der Torhüter. Ein Indiz für gutes Stellungsspiel und Winkel verkürzen.`); }
  if (P.nine != null && P.nine >= 75) { tags.push('Distanzwurf'); lines.push(`Stark gegen Würfe aus der Distanz: ${f1(s[K.nine[0]])} % gehalten (${besser(P.nine)}).`); }
  if (P.m7 != null && P.m7 >= 80 && (s.goalKeeperSevenMetreShotsSaved || 0) >= 4 && s.goalKeeperSevenMetreSaveAccuracy >= 25) { tags.push('7-m-Duell'); lines.push(`Stark im 7-m-Duell: ${f1(s[K.m7[0]])} % der Siebenmeter gehalten (${besser(P.m7)}).`); }
  if ((s.assists || 0) >= 3) { tags.push('Einleitung Gegenstoß'); lines.push(`Leitet Angriffe ein: ${s.assists} Assists, ein Hinweis auf Einleitung Gegenstoß nach Paraden.`); }
  for (const [k, [f, l]] of Object.entries(K)) { if (P[k] == null) continue; if (P[k] >= 80) plus.push(`${l}: ${f1(s[f])} % (${besser(P[k])})`); if (P[k] <= 20) minus.push(`${l}: ${f1(s[f])} % (${besser(P[k])})`); }
  return { tags, lines, plus: plus.slice(0, 4), minus: minus.slice(0, 3), n: pool.length, basis: 'Vergleich mit allen Torhütern der laufenden Saison (mind. 5 Einsätze; je Wurfart erst ab 25 Würfen, Siebenmeter ab 10).' };
}

export function teamStyle(D, teamId) {
  const T = D.team.filter(r => (r.stats?.games || 0) >= 3), TL = D.timeline;
  const val = r => { const s = r.stats, fg = s.fieldGoalsScored || 1, g = s.games || 1, tid = TL?.teamMap?.[r.team], bt = TL?.breakthroughs?.teams?.[tid]?.season, tg = TL?.teams?.[tid]?.games || 0;
    return { dist: ((s.nineMetreGoalsScored || 0) + (s.backCourtGoalsScored || 0)) / fg, wing: (s.wingGoalsScored || 0) / fg, piv: (s.pivotGoalsScored || 0) / fg,
      fb: (s.fastBreakGoalsScored || 0) / fg, bt: bt && tg ? bt.goals / tg : null, goals: (s.goalsScored || 0) / g, quote: s.shootingAccuracy,
      steals: (s.steals || 0) / g, blocks: (s.blocks || 0) / g, svq: s.goalKeeperSaveAccuracy, ga: (s.goalKeeperGoalsAgainst || 0) / g, tf: (s.technicalFaults || 0) / g }; };
  const me = T.find(r => r.team === teamId); if (!me) return null;
  const all = T.map(val), v = val(me), P = {};
  for (const k of Object.keys(v)) P[k] = v[k] == null ? null : rank(all.map(x => x[k]).filter(x => x != null), v[k], ['ga', 'tf'].includes(k) ? -1 : 1);
  const avg = k => { const xs = all.map(x => x[k]).filter(x => x != null); return xs.reduce((a, b) => a + b, 0) / xs.length; };
  const tags = [], lines = [], plus = [], minus = [];
  const tag = t => { if (!tags.includes(t)) tags.push(t); };
  const sh = (k, t, txt) => { if (P[k] >= 80) { tag(t); lines.push(`${txt}: ${pc(v[k])} der Feldtore (Ligaschnitt ${pc(avg(k))}).`); } };
  { const s = me.stats, fg = s.fieldGoalsScored || 0; if (fg) { const near = Math.max(0, fg - (s.nineMetreGoalsScored || 0) - (s.backCourtGoalsScored || 0) - (s.wingGoalsScored || 0) - (s.pivotGoalsScored || 0) - (s.fastBreakGoalsScored || 0));
    lines.push(`Woher die Feldtore kommen: Distanzwurf ${pc(v.dist)}, von Außen ${pc(v.wing)}, vom Kreis ${pc(v.piv)}, Gegenstoß ${pc(v.fb)}, von der Torraumlinie inkl. Durchbruch ${pc(near / fg)}.`); } }
  sh('dist', 'Distanzwurf', 'Viele Tore aus der Distanz'); sh('piv', 'Kreisläufer', 'Viel über den Kreis'); sh('wing', 'Breite / Tiefe', 'Viel über die Breite und die Außen'); sh('fb', 'Tempospiel', 'Viele Gegenstoßtore');
  if (P.bt >= 80) { tag('Breite / Tiefe'); tag('Durchbruch'); lines.push(`Attackiert häufig die Tiefe: ${f1(v.bt)} Tore nach Durchbruch pro Spiel (Ligaschnitt ${f1(avg('bt'))}).`); }
  if (P.steals >= 80) { tag('Ballgewinn'); lines.push(`Viele Ballgewinne: ${f1(v.steals)} pro Spiel (Ligaschnitt ${f1(avg('steals'))}).`); }
  if (P.blocks >= 80) { tag('Wurfblock'); lines.push(`Viele Wurfblocks: ${f1(v.blocks)} pro Spiel (Ligaschnitt ${f1(avg('blocks'))}).`); }
  const pm = (k, l, f) => { if (P[k] == null) return; if (P[k] >= 80) plus.push(`${l}: ${f(v[k])}`); if (P[k] <= 20) minus.push(`${l}: ${f(v[k])}`); };
  pm('quote', 'Wurfquote', x => f1(x) + ' %'); pm('svq', 'Paradenquote der Torhüter', x => f1(x) + ' %'); pm('tf', 'technische Fehler pro Spiel', f1); pm('ga', 'Gegentore pro Spiel', f1); pm('goals', 'Tore pro Spiel', f1);
  return { tags, lines, plus, minus, n: T.length, basis: 'Vergleich mit allen Teams der laufenden Saison. Durchbrüche aus den Spielberichten.' };
}

export function styleHTML(st, esc, title = 'Spielstil') {
  if (!st) return '';
  const empty = !st.tags.length && !st.lines.length && !st.plus.length && !st.minus.length;
  return `<section class="profile-section playstyle"><div class="section-heading"><h2>${esc(title)}</h2><span>aus den Daten abgeleitet</span></div>
  ${st.tags.length ? `<div class="ps-tags">${st.tags.map(t => `<a class="ps-tag" href="./?league=scout#glossar?b=${encodeURIComponent(t)}" title="Im Glossar erklärt">${esc(t)}</a>`).join('')}</div>` : ''}
  ${st.lines.length ? `<ul class="ps-lines">${st.lines.map(l => `<li>${esc(l)}</li>`).join('')}</ul>` : ''}
  ${st.plus.length || st.minus.length ? `<div class="ps-pm">${st.plus.length ? `<div><b>Stärken</b>${st.plus.map(x => `<span>${esc(x)}</span>`).join('')}</div>` : ''}${st.minus.length ? `<div><b>Schwächen / Risiken</b>${st.minus.map(x => `<span>${esc(x)}</span>`).join('')}</div>` : ''}</div>` : ''}
  ${empty ? '<p class="ps-note">Ausgeglichenes Profil ohne auffällige Ausschläge gegenüber der Positionsgruppe.</p>' : ''}
  <p class="ps-note">${esc(st.basis)} Regelbasiert, ohne Video. Die Begriffe sind im Glossar erklärt.</p></section>`;
}

// Saisonrang nach Ø HPI innerhalb der eigenen Position (mind. 5 Spieltage mit HPI).
export function positionRank(D, playerId, position, minDays = 5) {
  if (!position || !D.hpi?.length) return null;
  const posOf = {}; for (const r of D.roster) if (!posOf[r.player]) posOf[r.player] = r.position;
  const pool = D.hpi.filter(h => posOf[h.dc_id] === position && h.index?.avg != null && (h.index.matchdays || 0) >= minDays).sort((a, b) => b.index.avg - a.index.avg);
  const i = pool.findIndex(h => h.dc_id === playerId);
  return { rank: i >= 0 ? i + 1 : null, n: pool.length, label: POSN[position] || position, minDays };
}
