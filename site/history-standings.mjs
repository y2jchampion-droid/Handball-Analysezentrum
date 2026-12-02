import {buildStandings} from './standings.mjs';

const escapeHtml = value => String(value ?? '').replace(/[&<>"']/g, char => (
  {'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[char]
));

function selector(key, label, options, selected) {
  return `<label>${label}<select data-history="${key}">${options.map(([value, name]) =>
    `<option value="${value}" ${value === selected ? 'selected' : ''}>${name}</option>`
  ).join('')}</select></label>`;
}

export function historyStandings(data, season, filters = {}) {
  const venue = filters.historyVenue || 'all';
  const leg = filters.historyLeg || 'all';
  const hasHalves = data.matches.some(m => m.halves);
  const period = hasHalves ? filters.historyPeriod || 'full' : 'full';
  const clubs = data.standings?.length ? data.standings : data.team.map(r => ({id:r.team_id,name:r.team}));
  const legs = clubs.length - 1;
  const controls = [
    selector('historyVenue','Spielort',[['all','Gesamt'],['home','Heim'],['away','Auswärts']],venue),
    selector('historyLeg','Saisonhälfte',[['all','Ganze Saison'],['first',`Hinrunde · Spieltage 1–${legs}`],['second',`Rückrunde · ab Spieltag ${legs + 1}`]],leg),
  ];
  if (hasHalves) controls.push(selector('historyPeriod','Spielabschnitt',[['full','Gesamtes Spiel'],['first','1. Halbzeit'],['second','2. Halbzeit']],period));

  const official = venue === 'all' && leg === 'all' && period === 'full' && data.standings?.length > 0;
  let rows, note;
  if (official) {
    rows = data.standings;
    note = 'Offizielle HBL-Tabelle' + (season === '2019/20' ? ' · Platzierung nach Punktequotient.' : '.');
  } else {
    const matches = data.matches.filter(m => {
      if (leg === 'all') return true;
      const round = Number(m.spieltag);
      return round > 0 && (leg === 'first' ? round <= legs : round > legs);
    }).map(m => ({
      homeId:m.heim_id, awayId:m.gast_id, heimtore:m.heimtore,
      auswaertstore:m.gasttore, halves:m.halves, status:'CONFIRMED'
    }));
    const calculated = buildStandings({teams:clubs,matches},{venue,period});
    rows = calculated.rows.map((r,i) => ({...r, position:i+1, points:r.points + ':' + r.againstPoints}));
    note = `Aus ${calculated.used} bestätigten Ergebnissen berechnet. Rangfolge nach Pluspunkten, Minuspunkten und Tordifferenz.`;
    if (calculated.missing) note += ` Für ${calculated.missing} Spiele fehlt ein bestätigter Halbzeitstand.`;
  }
  const headings = ['Platz','Verein','Spiele','Siege','Remis','Niederlagen','Tore','Punkte'];
  const body = rows.map(row => {
    const href = '#team/' + encodeURIComponent(row.id) + '?season=' + encodeURIComponent(season);
    const name = row.played ? `<a href="${href}">${escapeHtml(row.name)}</a>` : escapeHtml(row.name);
    return `<tr><td>${row.position}</td><th scope="row">${name}</th><td>${row.played}</td><td>${row.wins}</td><td>${row.draws}</td><td>${row.losses}</td><td>${row.gf}:${row.ga}</td><td>${escapeHtml(row.points)}</td></tr>`;
  }).join('');
  return `<div class="filters">${controls.join('')}</div><p class="sub">${note}</p><div class="card table-scroll"><table><thead><tr>${headings.map(label => `<th scope="col">${label}</th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>`;
}
