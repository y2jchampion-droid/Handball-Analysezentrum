// Form und Verfügbarkeit aus den Kaderdaten (HBL-Spielberichtsbögen) und dem HPI je Spieltag.
// Liefert kurze Hinweise für Profil, Spielersuche und Shortlist.
export function playerStatus(D, team, player) {
  const out = [], sq = D.squad?.players?.[team + '|' + player];
  if (sq?.last?.length) {
    const L = sq.last; let miss = 0;
    for (let i = L.length - 1; i >= 0 && L[i] < 0; i--) miss++;
    const tg = D.squad?.teamGames?.[team] || 0, regular = tg && sq.squad / tg >= .5 && sq.apps >= 4; // nur Spieler, die sonst zum Kader gehören
    if (miss >= 1 && regular) out.push({ k: 'out', t: miss === 1 ? 'Zuletzt nicht im Kader' : `${miss} Spiele nicht im Kader`, d: miss === 1 ? 'Im letzten Teamspiel nicht im Spielberichtsbogen (z. B. Verletzung oder Pause).' : `In den letzten ${miss} Teamspielen nicht im Spielberichtsbogen (z. B. Verletzung).` });
    const played = L.filter(x => x >= 0), recent = played.slice(-3), season = sq.squad ? sq.min / sq.squad : null;
    if (!miss && recent.length === 3 && season != null && sq.squad >= 6) {
      const r = recent.reduce((a, b) => a + b, 0) / 3, diff = r - season;
      if (diff >= 6 && r >= season * 1.25) out.push({ k: 'up', t: 'Spielzeit steigt', d: `Letzte 3 Kaderspiele Ø ${Math.round(r)} Min., Saison Ø ${Math.round(season)} Min.` });
      else if (diff <= -6 && r <= season * .75) out.push({ k: 'down', t: 'Spielzeit sinkt', d: `Letzte 3 Kaderspiele Ø ${Math.round(r)} Min., Saison Ø ${Math.round(season)} Min.` });
    }
  }
  const tr = (D.hpiTrends?.[player] || []).filter(x => Number.isFinite(x[1]));
  if (tr.length >= 8) {
    const last5 = tr.slice(-5).map(x => x[1]), all = tr.map(x => x[1]);
    const a5 = last5.reduce((a, b) => a + b, 0) / 5, aa = all.reduce((a, b) => a + b, 0) / all.length;
    if (a5 - aa >= 5) out.push({ k: 'hot', t: 'In Form', d: `Ø HPI der letzten 5 Spiele ${a5.toFixed(1).replace('.', ',')}, Saison ${aa.toFixed(1).replace('.', ',')}.` });
    else if (a5 - aa <= -5) out.push({ k: 'cold', t: 'Formtief', d: `Ø HPI der letzten 5 Spiele ${a5.toFixed(1).replace('.', ',')}, Saison ${aa.toFixed(1).replace('.', ',')}.` });
  }
  return out;
}
const ICON = { out: '⛔', up: '↑', down: '↓', hot: '▲', cold: '▼' };
const SHORT = s => s.k === 'out' ? (s.t.match(/^(\d+)/) ? `fehlt (${s.t.match(/^(\d+)/)[1]})` : 'fehlt') : { up: 'Spielzeit ↑', down: 'Spielzeit ↓', hot: 'in Form', cold: 'Formtief' }[s.k];
export const statusHTML = (list, esc, small = false) => list.length ? `<span class="st-list${small ? ' st-small' : ''}">${list.map(s => `<span class="st st-${s.k}" title="${esc(s.t + ': ' + s.d)}">${small ? esc(SHORT(s)) : ICON[s.k] + ' ' + esc(s.t)}</span>`).join('')}</span>` : '';
