// Expected Goals (xG): Teams, Feldspieler, Torhüter. Daten: data/xg.json (scripts/xg.py)
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);
const num = (v, d = 1) => v == null ? '–' : Number(v).toLocaleString('de-DE', {minimumFractionDigits: d, maximumFractionDigits: d});
const sgn = (v, d = 1) => v == null ? '–' : (v > 0 ? '+' : v < 0 ? '−' : '±') + num(Math.abs(v), d);
const tone = v => v > 0.05 ? 'color:#2c7a4b;font-weight:650' : v < -0.05 ? 'color:#b4232f;font-weight:650' : '';
let pending;

const VIEWS = {
  teams: {
    label: 'Teams', sort: 'xgPerGame',
    cols: [
      ['name', 'Team', r => `<a href="#team/${esc(r.id)}">${esc(r.name)}</a>`],
      ['games', 'Sp.', r => r.games, 0],
      ['goals', 'Tore', r => r.goals, 0],
      ['xg', 'xG', r => num(r.xg)],
      ['diff', 'Tore − xG', r => `<span style="${tone(r.diff)}">${sgn(r.diff)}</span>`],
      ['xgPerGame', 'xG/Spiel', r => num(r.xgPerGame, 2)],
      ['xgotPerGame', 'xGOT/Spiel', r => num(r.xgotPerGame, 2)],
      ['xgaPerGame', 'xGA/Spiel', r => num(r.xgaPerGame, 2)],
      ['xgotaPerGame', 'xGOT gegen/Spiel', r => num(r.xgotaPerGame, 2)],
      ['xgBal', 'xG-Bilanz/Spiel', r => `<span style="${tone(r.xgBal)}">${sgn(r.xgBal, 2)}</span>`],
      ['gaDiff', 'Gegentore − xGA', r => `<span style="${tone(-r.gaDiff)}">${sgn(r.gaDiff)}</span>`],
    ],
    prep: rows => rows.map(r => ({...r, xgBal: r.xgPerGame - r.xgaPerGame, gaDiff: r.ga - r.xga})),
  },
  players: {
    label: 'Feldspieler', sort: 'xg',
    cols: [
      ['name', 'Spieler', r => `<a href="#player/${esc(r.id)}">${esc(r.name)}</a><span class="sub">${esc(r.teamName)}</span>`],
      ['games', 'Sp.', r => r.games, 0],
      ['shots', 'Würfe', r => r.shots, 0],
      ['goals', 'Tore', r => r.goals, 0],
      ['xg', 'xG', r => num(r.xg)],
      ['diff', 'Tore − xG', r => `<span style="${tone(r.diff)}">${sgn(r.diff)}</span>`],
      ['xgNp', 'xG ohne 7 m', r => num(r.xgNp)],
      ['diffNp', 'Tore − xG ohne 7 m', r => `<span style="${tone(r.diffNp)}">${sgn(r.diffNp)}</span>`],
      ['xgShot', 'xG/Wurf', r => num(r.xgShot, 2)],
      ['sot', 'Würfe aufs Tor', r => r.sot ?? '–', 0],
      ['xgot', 'xGOT', r => num(r.xgot)],
      ['diffOt', 'Tore − xGOT', r => `<span style="${tone(r.diffOt)}">${sgn(r.diffOt)}</span>`],
    ],
    prep: rows => rows.map(r => ({...r, diffNp: r.goalsNp - r.xgNp, xgShot: r.shots ? r.xg / r.shots : null, diffOt: r.xgot == null ? null : r.gOt - r.xgot})),
  },
  keepers: {
    label: 'Torhüter', sort: 'prevented',
    cols: [
      ['name', 'Torhüter', r => `<a href="#player/${esc(r.id)}">${esc(r.name)}</a><span class="sub">${esc(r.teamName)}</span>`],
      ['games', 'Sp.', r => r.games, 0],
      ['faced', 'Würfe aufs Tor', r => r.faced, 0],
      ['saves', 'Paraden', r => r.saves, 0],
      ['ga', 'Gegentore', r => r.ga, 0],
      ['xga', 'xGOT gegen', r => num(r.xga)],
      ['prevented', 'Verhinderte Tore', r => `<span style="${tone(r.prevented)}">${sgn(r.prevented)}</span>`],
      ['per60', 'pro Spiel', r => `<span style="${tone(r.per60)}">${sgn(r.per60, 2)}</span>`],
      ['svPct', 'Quote', r => num(r.svPct) + ' %'],
      ['xSvPct', 'Erwartete Quote', r => num(r.xSvPct) + ' %'],
    ],
    prep: rows => rows.map(r => ({...r, per60: r.games ? r.prevented / r.games : null})),
  },
};

class XgStats extends HTMLElement {
  async connectedCallback() {
    this.textContent = 'xG-Daten werden geladen …';
    this.state = {view: this.getAttribute('view') || 'teams', team: '', min: '40', sort: null, dir: -1};
    try {
      pending ??= fetch((new URLSearchParams(location.search).get('league')==='hbl2'?'data/hbl2/':'data/')+'xg.json').then(r => { if (!r.ok) throw Error(); return r.json(); }).catch(e => { pending = null; throw e; });
      this.data = await pending;
      if (this.isConnected) this.draw();
    } catch { this.textContent = 'xG-Daten konnten nicht geladen werden.'; }
    this.onchange = e => { const k = e.target.name; if (k) { this.state[k] = e.target.value; this.draw(); } };
    this.onclick = e => {
      const v = e.target.closest('[data-view]'); if (v) { this.state.view = v.dataset.view; this.state.sort = null; this.draw(); return; }
      const s = e.target.closest('[data-sort]');
      if (s) { const k = s.dataset.sort; this.state.dir = this.state.sort === k ? -this.state.dir : -1; this.state.sort = k; this.draw(); }
    };
  }

  draw() {
    const d = this.data, s = this.state, V = VIEWS[s.view];
    const tn = Object.fromEntries(d.teams.map(t => [t.id, t.name]));
    let rows = V.prep(d[s.view].map(r => ({...r, teamName: tn[r.team] || ''})));
    if (s.view !== 'teams') {
      if (s.team) rows = rows.filter(r => r.team === s.team);
      const key = s.view === 'keepers' ? 'faced' : 'shots';
      rows = rows.filter(r => r[key] >= Number(s.min));
    }
    const sort = s.sort || V.sort;
    rows.sort((a, b) => {
      const x = a[sort], y = b[sort];
      if (typeof x === 'string' || typeof y === 'string') return s.dir * -String(x ?? '').localeCompare(String(y ?? ''), 'de');
      return s.dir * ((x ?? -1e9) - (y ?? -1e9));
    });
    const tabs = Object.entries(VIEWS).map(([k, v]) => `<button class="btn ${k === s.view ? '' : 'light'} small" data-view="${k}">${v.label}</button>`).join(' ');
    const minOpts = s.view === 'keepers' ? [['0', 'Alle'], ['100', 'ab 100 Würfen'], ['200', 'ab 200 Würfen']] : [['0', 'Alle'], ['20', 'ab 20 Würfen'], ['40', 'ab 40 Würfen'], ['80', 'ab 80 Würfen']];
    if (!minOpts.some(o => o[0] === s.min)) s.min = minOpts[1][0];
    const filters = s.view === 'teams' ? '' :
      `<div class="filters"><div class="field"><label>Team</label><select name="team"><option value="">Alle Teams</option>${d.teams.slice().sort((a, b) => a.name.localeCompare(b.name, 'de')).map(t => `<option value="${esc(t.id)}" ${t.id === s.team ? 'selected' : ''}>${esc(t.name)}</option>`).join('')}</select></div>
       <div class="field"><label>Mindestens</label><select name="min">${minOpts.map(([v, l]) => `<option value="${v}" ${v === s.min ? 'selected' : ''}>${l}</option>`).join('')}</select></div></div>`;
    const head = V.cols.map(([k, l, , dd]) => `<th class="${k === 'name' ? '' : 'num'}"><button data-sort="${k}" aria-sort="${k === sort ? (s.dir < 0 ? 'descending' : 'ascending') : 'none'}">${l}${k === sort ? (s.dir < 0 ? ' ↓' : ' ↑') : ''}</button></th>`).join('');
    const body = rows.map(r => '<tr>' + V.cols.map(([k, , f]) => `<td class="${k === 'name' ? '' : 'num'}">${f(r)}</td>`).join('') + '</tr>').join('');
    const R = d.rates;
    const rateRows = Object.values(R).map(r => `<tr><td>${esc(r.label)}</td><td class="num">${num(100 * r.conv)} %</td><td class="num">${r.attempts.toLocaleString('de-DE')}</td><td class="num">${num(100 * r.goalOnTarget)} %</td><td class="num">${r.faced.toLocaleString('de-DE')}</td></tr>`).join('');
    const explain = {
      teams: 'xG = erwartete Tore aus allen eigenen Würfen (auch daneben und geblockt), xGOT = erwartete Tore nur aus den Würfen aufs Tor, xGA bzw. xGOT gegen = dasselbe für die Gegner. Eine positive xG-Bilanz heißt: Das Team erarbeitet sich bessere oder mehr Chancen, als es zulässt. Tore über xG sprechen für starke Abschlüsse, Gegentore unter xGA für starke Torhüter.',
      players: 'xG zählt alle Würfe, xGOT nur die Würfe aufs Tor (Tor oder Parade, aus den Sportradar-Ereignissen). Tore − xGOT zeigt, wie gut ein Spieler gegen die Torhüter abschließt. Tore − xG zeigt, wie viele Tore ein Spieler mehr (oder weniger) erzielt hat, als ein Ligaspieler mit denselben Wurfarten erwarten ließe. Siebenmeter sind separat ausweisbar.',
      keepers: 'xGOT gegen = erwartete Gegentore aus den Würfen aufs Tor (je Abschlussart × Ligaquote der Würfe aufs Tor, inkl. Siebenmeter). Verhinderte Tore = xGOT gegen − tatsächliche Gegentore. Würfe neben das Tor zählen hier nicht, weil der Torhüter sie nicht halten muss.',
    }[s.view];
    this.innerHTML = `<section class="profile-section"><div class="section-heading"><h2>xG · ${esc(V.label)}</h2><span>Quoten aus ${esc([...d.seasons].sort()[0])} bis ${esc([...d.seasons].sort().at(-1))}</span></div>
      <div style="padding:0 28px 18px"><p style="font-size:12px;color:#777;margin:0 0 14px">${explain}</p><div style="display:flex;gap:8px;flex-wrap:wrap">${tabs}</div></div>
      <div style="padding:0 28px">${filters}</div>
      <div class="table-scroll"><table><thead><tr>${head}</tr></thead><tbody>${body || '<tr><td>Keine Einträge</td></tr>'}</tbody></table></div>
      <details class="quiet-details" style="padding:0 28px 16px"><summary>So wird xG berechnet</summary>
      <p>Jeder Wurf bekommt die Trefferwahrscheinlichkeit seiner Abschlussart. Die Quoten stammen aus der laufenden und den drei vorherigen Spielzeiten zusammen, damit Ausreißer einer Saison geglättet werden. xG nutzt die Quote aller Würfe (inkl. Fehlwürfe und geblockter Würfe), xGOT und die Torhüterwerte die Quote der Würfe aufs Tor.</p>
      <div class="table-scroll"><table><thead><tr><th>Abschlussart</th><th class="num">Tore pro Wurf</th><th class="num">Würfe</th><th class="num">Tore pro Wurf aufs Tor</th><th class="num">Würfe aufs Tor</th></tr></thead><tbody>${rateRows}</tbody></table></div>
      <p>„Durchbruch/sonstige“ sind Feldwürfe ohne eigene Kategorie in der HBL-Statistik, überwiegend Durchbrüche. Würfe einer Art ganz ohne Treffer weist die HBL-Statistik nicht einzeln aus; sie zählen dort mit. Das Modell kennt nur die Abschlussart, nicht Wurfposition, Bedrängnis oder Stellung des Torhüters.</p></details></section>`;
  }
}
customElements.define('xg-stats', XgStats);
