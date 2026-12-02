import {selectLineup, LINEUP_POSITIONS} from './scouting.mjs';

const number = new Intl.NumberFormat('de-DE', {maximumFractionDigits: 2});
const escape = text => String(text ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
})[c]);
const fmt = (n, unit) => Number.isFinite(n) ? number.format(n) + (unit === '%' ? ' %' : '') : '–';
const rowKey = row => (row.spieler_id || '') + '|' + row.team_id;
const label = row => row.spieler_id ? row.spieler + ' · ' + row.team : row.team;
const link = (id, season, kind) => '#' + (kind === 'team' ? 'team' : 'player') + '/' + encodeURIComponent(id) + '?season=' + encodeURIComponent(season);
const select = (caption, key, options, selected) => '<label>' + escape(caption) + '<select data-comparison="' + key + '">' +
  options.map(([v,l]) => '<option value="' + escape(v) + '"' + (v === selected ? ' selected' : '') + '>' + escape(l) + '</option>').join('') + '</select></label>';

export function registerHistoryCompare({seasons, load, stats, value, metricsFor}) {
  if (customElements.get('history-compare')) return;
  class HistoryCompare extends HTMLElement {
    connectedCallback() {
      const initial = this.getAttribute('season');
      this.years = [seasons.includes(initial) ? initial : seasons[0], seasons[Math.min(seasons.indexOf(initial) + 1, seasons.length - 1)]];
      this.kind = 'field';
      this.basis = 'game';
      this.choices = ['', ''];
      this.onchange = event => {
        const key = event.target.dataset.comparison;
        if (!key) return;
        const selection = event.target.value;
        if (key === 'kind') {
          this.kind = selection;
          this.choices = ['', ''];
          if (this.kind === 'team' && this.basis === 'hour') this.basis = 'game';
        } else if (key === 'basis') this.basis = selection;
        else if (key.startsWith('year')) this.years[Number(key.slice(-1))] = selection;
        else this.choices[Number(key.slice(-1))] = selection;
        this.draw();
      };
      this.draw();
    }
    async draw() {
      const generation = this.generation = (this.generation || 0) + 1;
      this.setAttribute('aria-busy', 'true');
      if (!this.innerHTML) this.textContent = 'Vergleich wird geladen …';
      try {
        const data = await Promise.all(this.years.map(load));
        if (this.generation !== generation || !this.isConnected) return;
        const candidates = data.map(d => stats(d, this.kind).slice().sort((a,b) => label(a).localeCompare(label(b),'de')));
        const rows = candidates.map((list,i) => {
          const choice = this.choices[i];
          const playerId = choice.split('|')[0];
          return list.find(r => rowKey(r) === choice) || (playerId && list.find(r => r.spieler_id === playerId)) || list[0];
        });
        this.choices = rows.map(r => r ? rowKey(r) : '');
        const kinds = [['field','Feldspieler'],['keeper','Torhüter'],['team','Teams']];
        const bases = [['game','Pro Spiel'],['total','Saison gesamt']];
        if (this.kind !== 'team') bases.push(['hour','Pro 60 Minuten']);
        const options = seasons.map(s => [s,s]);
        const controls = rows.map((r,i) => {
          const order = i ? 'B' : 'A';
          return select('Saison ' + order, 'year' + i, options, this.years[i]) +
            select((this.kind === 'team' ? 'Verein ' : 'Spieler ') + order, 'entry' + i,
              candidates[i].map(r => [rowKey(r), label(r)]), this.choices[i]);
        }).join('');
        const heading = rows.map((r,i) => '<th scope="col">' + (r ? '<a href="' + link(r.spieler_id || r.team_id, this.years[i],this.kind) +
          '">' + escape(label(r)) + '</a>' : '–') + '<br>' + escape(this.years[i]) + '</th>').join('');
        const items = [['games','Spiele','fixed'], ...metricsFor(this.kind, data).filter(([k]) => k !== 'games')];
        const body = items.map(([key,name,unit]) => '<tr><th scope="row">' + escape(name) + '</th>' + rows.map(r =>
          '<td>' + fmt(r && value(r,key,unit,this.basis), unit) + '</td>').join('') + '</tr>').join('');
        this.innerHTML = '<div class="filters">' + select('Vergleich', 'kind', kinds, this.kind) +
          select('Bezugsbasis', 'basis', bases, this.basis) + controls + '</div><div class="card table-scroll"><table><thead><tr><th>Kennzahl</th>' +
          heading + '</tr></thead><tbody>' + body + '</tbody></table></div><p class="sub">Ein Strich kennzeichnet fehlende Werte oder Bezugsgrößen.</p>';
      } catch {
        if (this.generation === generation) {
          this.innerHTML = '<p>Vergleichsdaten konnten nicht geladen werden.</p><button class="btn light">Erneut laden</button>';
          this.querySelector('button').onclick = () => this.draw();
        }
      } finally {
        if (this.generation === generation) this.removeAttribute('aria-busy');
      }
    }
  }
  customElements.define('history-compare', HistoryCompare);
}

export function historicalLineup(data, season) {
  if (!data.hpi?.some(r => Number.isFinite(r.avg))) return '<p>Für diese Saison liegen keine HPI-Werte vor.</p>';
  const games = new Map();
  for (const match of data.matches) {
    for (const id of [match.heim_id, match.gast_id]) games.set(id, (games.get(id) || 0) + 1);
  }
  const eligible = new Map();
  for (const row of [...data.field, ...data.keeper]) {
    const total = games.get(row.team_id);
    if (total > 0 && row.games * 3 >= total * 2) eligible.set(rowKey(row), row);
  }
  const items = data.hpi.filter(r => eligible.has(rowKey(r))).map(r => ({
    dc_id:r.spieler_id, team:{dc_id:r.team_id}, position:r.position, firstname:r.spieler,
    index:{avg:r.avg,matchdays:r.matchdays}
  }));
  const slots = selectLineup(items, data.roster || []);
  const names = {LW:'Linksaußen', LB:'Rückraum links', CB:'Rückraum Mitte', RB:'Rückraum rechts', RW:'Rechtsaußen', P:'Kreis', G:'Tor'};
  const rows = LINEUP_POSITIONS.map(pos => '<tr><th scope="row">' + names[pos] + '</th>' + [0,1].map(rank => {
    const player = slots[pos][rank];
    if (!player) return '<td>–</td>';
    const row = eligible.get(player.player + '|' + player.team);
    return '<td><a href="' + link(player.player,season,'field') + '">' + escape(row.spieler) + '</a><br>' +
      escape(row.team) + ' · Ø HPI ' + fmt(player.hpi) + '<br>' + fmt(row.games) + ' von ' + fmt(games.get(player.team)) + ' Spielen</td>';
  }).join('') + '</tr>').join('');
  return '<h3>HPI-Mannschaft der Saison ' + escape(season) + '</h3><p>Mindestens zwei Drittel der Ligaspiele des Vereins und drei Spieltage mit HPI-Wertung.</p>' +
    '<div class="card table-scroll"><table><thead><tr><th>Position</th><th>1. Besetzung</th><th>2. Besetzung</th></tr></thead><tbody>' + rows + '</tbody></table></div>';
}
