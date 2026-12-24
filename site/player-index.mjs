// 7S-Index je HBL-Saison seit 2017/18 im Spielerprofil (Custom Element, lädt data/player-index.json selbst).
let P = null;
const load = () => P ??= fetch('data/player-index.json').then(r => r.ok ? r.json() : null).catch(() => null);
const de = (v, d = 1) => Number(v).toFixed(d).replace('.', ',');
const POS = { LW: 'LA', LB: 'RL', CB: 'RM', RB: 'RR', RW: 'RA', P: 'KM', G: 'TW' };
const zone = (v, s) => v >= s[3] ? ['Top 1 %', '#22c55e'] : v >= s[2] ? ['Top 5 %', '#1f8546'] : v >= s[1] ? ['Top 15 %', '#2f8a58'] : v >= s[0] ? ['über Ø', '#6aa37f'] : ['unter Ø', '#9a9a9a'];
class SevenIndex extends HTMLElement {
  async connectedCallback() {
    const id = this.getAttribute('player'), d = await load(), L = d?.players?.[id];
    if (!L?.length) { this.remove(); return; }
    const s = d.skala, W = 600, H = 210, pad = 40, vals = L.map(r => r[3]), lo = Math.min(64, Math.min(...vals) - 3), hi = Math.max(86, Math.max(...vals) + 3), x = i => pad + (L.length === 1 ? (W - 2 * pad) / 2 : i * (W - 2 * pad) / (L.length - 1)), y = v => H - 26 - (Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo) * (H - 50);
    const grid = s.map(v => `<line x1="30" x2="${W}" y1="${y(v)}" y2="${y(v)}" stroke="#d9ded9" stroke-dasharray="4 5"/><text x="0" y="${y(v) + 4}" font-size="11" fill="#8a8a8a">${de(v)}</text>`).join('');
    const line = L.map((r, i) => `${i ? 'L' : 'M'}${x(i)} ${y(r[3])}`).join(' ');
    const dots = L.map((r, i) => { const [, c] = zone(r[3], s); return `<circle cx="${x(i)}" cy="${y(r[3])}" r="${r[7] ? 7 : 5}" fill="${c}" stroke="#fff" stroke-width="2"/><text x="${x(i)}" y="${y(r[3]) - 12}" font-size="12" font-weight="800" text-anchor="middle" fill="currentColor">${de(r[3])}</text><text x="${x(i)}" y="${H - 6}" font-size="11" text-anchor="middle" fill="#8a8a8a">${r[0].slice(2)}</text>`; }).join('');
    const best = L.reduce((a, b) => b[3] > a[3] ? b : a);
    const rows = L.slice().reverse().map(r => { const [z, c] = zone(r[3], s); return `<tr><td>${r[0]}${r[0] === '2026/27' ? '*' : ''}</td><td><img src="assets/crests/${r[1]}.png" alt="" style="width:18px;height:18px;vertical-align:-4px;object-fit:contain" onerror="this.remove()"> ${POS[r[2]] || r[2]}</td><td>${r[8]}</td><td><b style="color:${c}">${de(r[3])}</b></td><td>${z}</td><td>${r[5]}. / ${r[6]}${r[7] ? '' : ' <small title="Nicht der Spieler mit den meisten Ballaktionen seines Teams auf der Position">(kein Stamm)</small>'}</td></tr>`; }).join('');
    this.innerHTML = `<section class="profile-section seven-index"><div class="section-heading"><h2>7S-Index seit 2017/18</h2><span>beste Saison: ${de(best[3])} (${best[0]})</span></div>
      <svg viewBox="0 0 ${W} ${H}" style="width:100%;height:auto;display:block;color:var(--ink,#111)" role="img" aria-label="7S-Index je Saison">${grid}<path d="${line}" fill="none" stroke="#22c55e" stroke-width="3" stroke-linejoin="round"/>${dots}</svg>
      <div class="table-scroll"><table class="si-table"><thead><tr><th>Saison</th><th>Team · Pos.</th><th>Spiele</th><th>Index</th><th>Stufe</th><th>Rang Position</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="ps-note">Eine Zahl pro Saison aus den wichtigsten Werten der Position, dazu HPI (20 %) und bei Feldspielern Crunch Time (10 %). Rang gegen alle Stammspieler-Saisons derselben Position in der HBL seit 2017/18. Skala der Stammspieler in CL und EL: 72,4 = Durchschnitt, 78,1 = Top 15 %, 81,3 = Top 5 %, 84,5 = Top 1 %. Große Punkte = Stammspieler-Saison. * Saison läuft, Stand ${d.stand.split('-').reverse().join('.')}.</p></section>`;
  }
}
if (!customElements.get('seven-index')) customElements.define('seven-index', SevenIndex);
