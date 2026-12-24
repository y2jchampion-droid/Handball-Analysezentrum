import { playerStatus } from './status.mjs';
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

// Alle Werte eines Feldspielers. Mengen werden auf 60 Minuten Einsatzzeit gerechnet (Spieler mit wenig Spielzeit
// werden so fair verglichen). Wurfarten, Durchbrüche und Siebenmeter aus den Spielverläufen (nur Spiele mit Spielbericht).
const MIN_MIN = 120; // ab so vielen Einsatzminuten gibt es Werte pro 60 Minuten
function values(D, row) {
  const s = row.stats || {}, g = s.games || 0; if (!g) return null;
  const T = D.timeline, sr = T?.playerMap?.[row.player], tid = T?.teamMap?.[row.team], tl = sr ? T.players?.[sr] : null;
  const tg = tl?.games || 0, gt = tl && !Array.isArray(tl.goalTypes) ? tl.goalTypes || {} : {};
  const bt = T?.breakthroughs?.players?.[tid + '|' + sr]?.season;
  const fieldTl = ['breakthrough', 'six', 'nine', 'back', 'wing', 'pivot', 'fast', 'free', 'unknown'].reduce((a, k) => a + (gt[k] || 0), 0);
  const share = k => fieldTl >= 12 ? (gt[k] || 0) / fieldTl : null;
  const tf = s.technicalFaults || 0, acts = (s.shots || 0) + (s.assists || 0) + tf;
  const cr = D.crunch?.find(c => c.dc_id === row.player && c.team?.dc_id === row.team)?.crunchtime;
  const M = mins(s.timeOnPlayingField), ok = M >= MIN_MIN, h = ok ? 60 / M : null;
  const per = x => ok ? x * h : null;
  const mTl = tg && g ? M * Math.min(1, tg / g) : 0, hTl = mTl >= MIN_MIN ? 60 / mTl : null; // Minuten in Spielen mit Spielbericht (Näherung)
  const dist = (s.nineMetreGoalsScored || 0) + (s.backCourtGoalsScored || 0);
  const distShots = ['nineMetre', 'backCourt'].reduce((a, k) => a + (s[k + 'ShootingAccuracy'] > 0 ? (s[k + 'GoalsScored'] || 0) / (s[k + 'ShootingAccuracy'] / 100) : 0), 0);
  return {
    goals: (s.goalsScored || 0) / g, assists: (s.assists || 0) / g, shots: (s.shots || 0) / g, minPerGame: M / g,
    goals60: per(s.goalsScored || 0), shots60: per(s.shots || 0), assists60: per(s.assists || 0), fb60: per(s.fastBreakGoalsScored || 0),
    steals60: per(s.steals || 0), blocks60: per(s.blocks || 0), def60: per((s.steals || 0) + (s.blocks || 0)), susp60: per(s.twoMinuteSuspensions || 0),
    dist60: per(dist), distQuote: distShots >= 15 ? 100 * dist / distShots : null,
    quote: (s.shots || 0) >= 15 ? s.shootingAccuracy : null,
    bt60: hTl && bt ? bt.goals * hTl : null, btQuote: bt?.attempts >= 8 ? 100 * bt.goals / bt.attempts : null,
    btShare: share('breakthrough'), distShare: fieldTl >= 12 ? ((gt.nine || 0) + (gt.back || 0)) / fieldTl : null,
    sixShare: share('six'), pivShare: share('pivot'), fastShare: share('fast'),
    pen60: hTl ? (tl.penaltiesWon || 0) * hTl : null,
    sevenShare: (s.goalsScored || 0) >= 12 ? (s.sevenMetreGoalsScored || 0) / s.goalsScored : null,
    tfRate: acts >= 20 ? tf / acts : null,
    poss: mins(s.timeBallPossession) > 0 ? mins(s.timeBallPossession) / g : null,
    crunch: cr && (cr.matchdays || 0) >= 3 ? cr.avg : null,
    raw: { bt, pen: tl?.penaltiesWon || 0, tg, seven: s.sevenMetreGoalsScored || 0, gt, fieldTl, M, dist, goals: s.goalsScored || 0, shots: s.shots || 0 },
  };
}
const LOWER = new Set(['tfRate', 'susp60']); // kleiner ist besser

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

// Rolle nach Spielzeit. Grundlage sind nur die Spiele, in denen der Spieler im Kader stand (HBL-Spielberichtsbogen):
// Verletzungs- oder Fehlspiele zählen nicht. Ohne Kaderdaten: Spiele mit Einsatz.
export function playingRole(D, row) {
  if (D.meta?.hasMinutes === false) return null;
  const s = row?.stats || {}, total = mins(s.timeOnPlayingField); if (!total || !s.games) return null;
  const tg = D.squad?.teamGames?.[row.team] || D.team?.find(t => t.team === row.team)?.stats?.games || 0; if (!tg) return null;
  const sq = D.squad?.players?.[row.team + '|' + row.player];
  const squad = sq?.squad || s.games, sqMin = sq?.min ?? total;
  const pos = row.position, src = pos === 'G' ? D.keeper : D.field;
  const posOf = Object.fromEntries(D.roster.map(r => [r.team + '|' + r.player, r.position]));
  const perSq = r => { const q = D.squad?.players?.[r.team + '|' + r.player], m = mins(r.stats?.timeOnPlayingField); return q?.squad ? (q.min ?? m) / q.squad : m / Math.max(1, r.stats?.games || 1); };
  const mates = src.filter(r => r.team === row.team && posOf[r.team + '|' + r.player] === pos).map(r => ({ id: r.player, m: perSq(r) })).sort((a, b) => b.m - a.m);
  const teamRank = mates.findIndex(x => x.id === row.player) + 1 || null;
  const perSquad = sqMin / squad, app = perSquad / 60;
  const role = app >= .55 || (teamRank === 1 && app >= .45) ? 'Stammspieler' : app >= .25 ? 'Rotationsspieler' : 'Ergänzungsspieler';
  return { total: sqMin, perSquad, perGame: total / s.games, app, squad, games: s.games, teamGames: tg, teamRank, nPos: mates.length, role, hasSquad: !!sq };
}

export function playerStyle(D, row) {
  const st = playerStyleCore(D, row);
  if (st) { try { st.status = playerStatus(D, row.team, row.player); } catch (e) { st.status = []; } }
  return st;
}
function playerStyleCore(D, row) {
  if (!row?.stats || (row.stats.games || 0) < 5) return null;
  if (row.position === 'G') return keeperStyle(D, row);
  if (!GROUP[row.position]) return null;
  const r = percentiles(D, row); if (!r) return null;
  const { v, p, grp } = r, R = v.raw, G = GNAME[grp];
  const tags = [], lines = [], plus = [], minus = [];
  const hi = (k, t) => p[k] != null && p[k] >= t, lo = (k, t) => p[k] != null && p[k] <= t;
  const tag = t => { if (!tags.includes(t)) tags.push(t); };
  const role = playingRole(D, row);
  roleLine(D, row, tag, lines, role);
  const few = role && role.app < .45; // wenig Spielzeit je Kaderspiel

  // Angriff gegen Abwehr: Torbeteiligung und Abschlüsse gegen Ballgewinne und Wurfblocks, alles pro 60 Minuten
  const offKeys = grp === 'B' ? ['goals60', 'assists60', 'shots60'] : ['goals60', 'shots60'];
  const offP = offKeys.map(k => p[k]).filter(x => x != null), off = offP.length ? offP.reduce((a, b) => a + b, 0) / offP.length : null;
  const def = p.def60;
  let spec = null; // 'off' = eher Angriff, 'def' = eher Abwehr
  if (off != null && def != null) {
    if (off >= 70 && def <= 25) {
      spec = 'off';
      lines.push(few ? `Stark im Angriff, in der Abwehr kaum Aktionen: Torbeteiligung pro 60 Minuten besser als ${Math.round(off)} %, Ballgewinne und Wurfblocks nur besser als ${Math.round(def)} %. Mit ${Math.round(role.perSquad)} Minuten pro Kaderspiel ein Hinweis auf einen Angriff-Abwehr-Wechsel, fehlende Abwehraktionen sind dann keine Schwäche.`
        : `Stark im Angriff, in der Abwehr unauffällig: Torbeteiligung pro 60 Minuten besser als ${Math.round(off)} %, Ballgewinne und Wurfblocks nur besser als ${Math.round(def)} % der ${G}.`);
      if (few) tag('Angriff-Abwehr-Wechsel');
    } else if (def >= 75 && off <= 30 && (grp !== 'W' || v.def60 >= 1)) {
      spec = 'def';
      lines.push(few ? `Stark in der Abwehr, im Angriff kaum beteiligt: ${f1(v.def60)} Ballgewinne und Wurfblocks pro 60 Minuten (besser als ${Math.round(def)} %). Mit ${Math.round(role.perSquad)} Minuten pro Kaderspiel ein Hinweis auf einen Angriff-Abwehr-Wechsel, wenige Tore sind dann keine Schwäche.`
        : `Stark in der Abwehr, im Angriff wenig beteiligt: ${f1(v.def60)} Ballgewinne und Wurfblocks pro 60 Minuten (besser als ${Math.round(def)} %), Torbeteiligung nur besser als ${Math.round(off)} %.`);
      if (few) tag('Angriff-Abwehr-Wechsel');
    }
  }

  // Kaum Angriffsbeteiligung trotz viel Spielzeit: spricht für eine Rolle vor allem in der Abwehr, auch wenn
  // Abwehraktionen fehlen (Wurfblocks erfasst die HBL nur lückenhaft)
  let defRole = spec === 'def' && few;
  if (!spec && off != null && ((grp !== 'W' && off <= 15 && R.M >= 300) || (grp === 'W' && off <= 10 && (v.shots60 ?? 9) <= 1.5 && R.M >= 150))) {
    spec = 'def'; defRole = true; tag('Angriff-Abwehr-Wechsel');
    lines.push(`Im Angriff kaum beteiligt: Torbeteiligung pro 60 Minuten nur besser als ${Math.round(off)} % der ${G}${role ? `, bei ${Math.round(role.perSquad)} Minuten pro Kaderspiel` : ''}. Das spricht für eine Rolle vor allem in der Abwehr (Angriff-Abwehr-Wechsel). Wenige Tore sind dann keine Schwäche. Wurfblocks und Ballgewinne erfasst die HBL nur lückenhaft.`);
  }

  // Abschlussprofil (Wurfarten aus den Spielverläufen): immer, sobald genug Feldtore erfasst sind
  if (R.fieldTl >= 12) {
    const top = Object.entries(TYPE).map(([k, l]) => [l, (R.gt[k] || 0) / R.fieldTl]).filter(x => x[1] >= .15).sort((a, b) => b[1] - a[1]).slice(0, 3);
    if (top.length) lines.push(`Woher seine Feldtore kommen (${R.fieldTl} erfasst): ${top.map(([l, x]) => `${l} ${pc(x)}`).join(', ')}.`);
  }
  else if (R.tg) lines.push(`Zu wenige Feldtore für ein Wurfprofil: ${R.fieldTl} in ${R.tg} Spielen mit Spielbericht.`);

  // Torgefahr im Verhältnis zur Spielzeit
  const noThreat = grp !== 'W' && spec !== 'def' && lo('shots60', 25) && lo('goals60', 25) && R.M >= 300;
  if (noThreat) lines.push(`Kaum Torgefahr: ${v.goals60.toFixed(1).replace(".", ",")} Tore aus ${v.shots60.toFixed(1).replace(".", ",")} Würfen pro 60 Minuten. Nur ${Math.round(p.shots60)} % der ${G} werfen noch seltener.`);
  if (grp === 'P' && hi('goals60', 75)) { tag('Anspiel an den Kreis'); lines.push(`Torgefährlich am Kreis: ${f1(v.goals60)} Tore pro 60 Minuten (${besser(p.goals60)} der Kreisläufer)${v.quote != null ? `, Wurfquote ${f1(v.quote)} %` : ''}.`); }
  if (grp !== 'P' && hi('goals60', 80) && v.quote != null) lines.push(`Torgefährlich: ${f1(v.goals60)} Tore pro 60 Minuten (${besser(p.goals60)}), Wurfquote ${f1(v.quote)} %.`);

  const deep = (hi('bt60', 70) && v.bt60 >= .8) || (!noThreat && !defRole && v.btShare != null && v.btShare >= .4 && R.bt?.goals >= 8);
  const draws = hi('pen60', 75) && R.pen >= 5;
  if (deep) { tag('Durchbruch'); tag('Breite / Tiefe');
    const btTxt = R.bt ? ` (${R.bt.goals} von ${R.bt.attempts} Versuchen verwandelt)` : '';
    lines.push(v.bt60 != null && p.bt60 >= 70
      ? `Attackiert häufig die Tiefe: ${f1(v.bt60)} Tore nach Durchbruch pro 60 Minuten${btTxt}, ${p.bt60 >= 99.5 ? 'Bestwert aller ' + G : besser(p.bt60) + ' der ' + G}.`
      : `Sucht vor allem die Tiefe: ${pc(v.btShare)} seiner Feldtore fallen nach Durchbruch${btTxt}.`); }
  if (draws && grp === 'P') { tag('Siebenmeter'); lines.push(`Holt am Kreis viele Siebenmeter heraus: ${R.pen} in ${R.tg} Spielen mit Spielbericht (${f2(v.pen60)} pro 60 Minuten, ${besser(p.pen60)}).`); }
  else if (draws) { tag('1-gegen-1'); tag('Siebenmeter'); lines.push(`Holt viele Siebenmeter heraus: ${R.pen} in ${R.tg} Spielen mit Spielbericht (${f2(v.pen60)} pro 60 Minuten, ${besser(p.pen60)}). Ein Hinweis auf viel Druck im 1-gegen-1.`); }
  // Distanzwurf nur bei echter Menge im Ligavergleich, nicht nur als Anteil an wenigen Toren
  if (grp === 'B' && hi('dist60', 75) && R.dist >= 10) { tag('Distanzwurf'); lines.push(`Viele Tore aus der Distanz: ${f1(v.dist60)} pro 60 Minuten (${besser(p.dist60)})${v.distQuote != null ? `, Quote ${f1(v.distQuote)} %` : ''}.`); }
  else if (grp === 'B' && v.distShare >= .4 && lo('dist60', 50)) lines.push(`Wirft vor allem aus der Distanz (${pc(v.distShare)} seiner Feldtore), im Ligavergleich aber wenig: ${f1(v.dist60 ?? 0)} Distanztore pro 60 Minuten${v.distQuote != null ? `, Quote ${f1(v.distQuote)} %` : ''}.`);
  if (grp === 'W' && hi('fb60', 75)) { tag('Gegenstoß'); lines.push(`Stark im Umschalten: ${f1(v.fb60)} Gegenstoßtore pro 60 Minuten (${besser(p.fb60)}).`); }
  if (grp === 'W' && v.sixShare != null && (v.sixShare + (v.pivShare || 0)) >= .25 && (hi('sixShare', 85) || hi('pivShare', 85))) { tag('Einlaufen'); lines.push(`Viele Tore aus der Mitte statt vom Flügel (${pc(v.sixShare + (v.pivShare || 0))} der Feldtore), ein Indiz für Einlaufen oder Übergänge.`); }
  if (grp === 'P' && hi('fastShare', 85) && v.fastShare >= .15) { tag('Gegenstoß'); lines.push(`Ungewöhnlich viele Gegenstoßtore für einen Kreisläufer (${pc(v.fastShare)} seiner Feldtore).`); }
  if (grp === 'W' && v.quote != null && (hi('quote', 80) || lo('quote', 20))) lines.push(`${hi('quote', 80) ? 'Sicherer' : 'Unsicherer'} Abschluss: ${f1(v.quote)} % Wurfquote (${besser(p.quote)} der Außenspieler).`);

  // Vorlagen: Assist bei vielen Vorlagen (pro 60 Minuten oder pro Spiel); Spielmacher, wenn er auf Rückraum Mitte spielt
  // oder mehr vorbereitet als selbst trifft (gilt auch für Halbpositionen, z. B. Rückraum links mit Spielmacherrolle)
  const assistRole = grp === 'B' && (hi('assists60', 70) || hi('assists', 80));
  if (assistRole) {
    tag('Assist');
    if (row.position === 'CB' || v.assists60 > v.goals60) tag('Spielmacher');
    lines.push(noThreat ? `Seine Rolle ist das Vorbereiten: ${f1(v.assists60)} Assists pro 60 Minuten (${besser(p.assists60)}) und ${f1(v.assists)} pro Spiel (${besser(p.assists)}), selbst aber kaum Abschlüsse.`
      : `Viele Vorlagen: ${f1(v.assists60)} Assists pro 60 Minuten (${besser(p.assists60)}), ${f1(v.assists)} pro Spiel.`);
  } else if (grp !== 'B' && hi('assists60', 85) && v.assists >= .5) { tag('Assist'); lines.push(`Für einen ${grp === 'P' ? 'Kreisläufer' : 'Außenspieler'} ungewöhnlich viele Vorlagen: ${f1(v.assists60)} pro 60 Minuten (${besser(p.assists60)}).`); }
  if (grp === 'B' && hi('poss', 80)) lines.push(`Viel am Ball: im Schnitt ${f1(v.poss)} Minuten Ballbesitz pro Spiel (${besser(p.poss)}).`);
  if (v.sevenShare != null && v.sevenShare >= .25 && R.seven >= 10) { tag('Siebenmeter'); lines.push(`Siebenmeterschütze: ${R.seven} Tore per Siebenmeter, ${pc(v.sevenShare)} seiner Tore.`); }

  // Abwehr
  if (hi('steals60', 85) && (v.steals60 || 0) >= .6) { tag('Ballgewinn'); lines.push(`Viele Ballgewinne: ${f2(v.steals60)} pro 60 Minuten (${besser(p.steals60)}).`); }
  if (hi('blocks60', 85) && (v.blocks60 || 0) >= .4) { tag('Wurfblock'); lines.push(`Viele Wurfblocks: ${f2(v.blocks60)} pro 60 Minuten (${besser(p.blocks60)}).`); }

  // Stärken und Schwächen gegen die Positionsgruppe, Mengen pro 60 Minuten.
  // Bei Angriff-Abwehr-Wechsel zählen fehlende Werte der jeweils anderen Seite nicht als Schwäche.
  const M_ = [['goals60', 'Tore pro 60 Min.', f1, 'off'], ['shots60', 'Würfe pro 60 Min.', f1, 'off'], ['assists60', 'Assists pro 60 Min.', f1, 'off'], ['quote', 'Wurfquote', x => f1(x) + ' %', 'off'],
    ['bt60', 'Tore nach Durchbruch pro 60 Min.', f1, 'off'], ['btQuote', 'Quote nach Durchbruch', x => f1(x) + ' %', 'off'], ['pen60', 'herausgeholte Siebenmeter pro 60 Min.', f2, 'off'],
    ['fb60', 'Gegenstoßtore pro 60 Min.', f1, 'off'], ['crunch', 'Crunch Time', f1, null], ['steals60', 'Ballgewinne pro 60 Min.', f2, 'def'], ['blocks60', 'Wurfblocks pro 60 Min.', f2, 'def'],
    ['tfRate', 'technische Fehler je Ballaktion', x => f1(100 * x) + ' %', 'off'], ['susp60', 'Zeitstrafen pro 60 Min.', f2, 'def']];
  const skip = side => (spec === 'off' && few && side === 'def') || (defRole && side === 'off');
  const ranked = M_.filter(([k]) => p[k] != null);
  const MINV = { blocks60: .4, steals60: .6, fb60: .6, assists60: .6, bt60: .6, pen60: .4 };
  for (const [k, l, f] of ranked.filter(([k]) => p[k] >= 85 && (MINV[k] == null || v[k] >= MINV[k])).sort((a, b) => p[b[0]] - p[a[0]]).slice(0, 5)) plus.push(`${l}: ${f(v[k])} (${besser(p[k])})`);
  if (noThreat) minus.push(`Torgefahr: ${f1(v.goals60)} Tore und ${f1(v.shots60)} Würfe pro 60 Min. (besser als ${Math.round(p.goals60)} % / ${Math.round(p.shots60)} %)`);
  const weakSkip = new Set(noThreat ? ['goals60', 'shots60'] : []);
  if (grp === 'W') ['assists60'].forEach(k => weakSkip.add(k)); // Außen bereiten selten vor
  if (grp === 'P') ['assists60', 'fb60'].forEach(k => weakSkip.add(k));
  for (const [k, l, f, side] of ranked.filter(([k, , , side]) => p[k] <= 15 && !skip(side) && !weakSkip.has(k)).sort((a, b) => p[a[0]] - p[b[0]]).slice(0, 3)) minus.push(`${l}: ${f(v[k])} (${besser(p[k])})`);
  return { tags, lines, plus, minus: minus.slice(0, 4), n: r.n,
    basis: `Vergleich mit allen ${G}n der laufenden Saison (mind. 5 Einsätze), Mengen pro 60 Minuten Einsatzzeit (ab ${MIN_MIN} Minuten). Wurfarten, Durchbrüche und herausgeholte Siebenmeter aus ${R.tg} Spielen mit Spielbericht.` };
}

const POSN = { LW: 'Linksaußen', RW: 'Rechtsaußen', LB: 'Rückraum links', CB: 'Rückraum Mitte', RB: 'Rückraum rechts', P: 'Kreisläufer', G: 'Torhüter' };
function roleLine(D, row, tag, lines, R = playingRole(D, row)) {
  if (!R) return;
  tag(R.role);
  const rk = R.teamRank && R.nPos > 1 ? ` Im Team Nr. ${R.teamRank} von ${R.nPos} auf ${POSN[row.position] || 'seiner Position'} nach Minuten pro Kaderspiel.` : '';
  const sq = R.hasSquad ? (R.squad < R.teamGames ? ` Im Kader in ${R.squad} von ${R.teamGames} Spielen, die übrigen Spiele zählen nicht (z. B. Verletzung).` : ` In allen ${R.teamGames} Spielen im Kader.`) : '';
  const unused = R.hasSquad && R.squad - R.games >= 2 ? ` In ${R.squad - R.games} Kaderspielen ohne Einsatz.` : '';
  lines.push(`${R.role}: Ø ${Math.round(R.perSquad)} Minuten pro Kaderspiel (${Math.round(R.total)} Minuten gesamt).${sq}${unused}${rk}`);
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
  ${st.status?.length ? `<ul class="ps-status" style="list-style:none;padding:0">${st.status.map(x => `<li><span class="st st-${x.k}">${esc(x.t)}</span> <span style="color:var(--muted,#8a8a8a)">${esc(x.d)}</span></li>`).join('')}</ul>` : ''}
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
