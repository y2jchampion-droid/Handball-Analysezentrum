import {analysisViews} from './analysis-views.mjs';
import {goalKinds} from './assist-network.mjs?v=passkarten-2';

export async function timelineStats() {
  const response = await fetch((new URLSearchParams(location.search).get('league')==='hbl2'?'data/hbl2/':'data/')+'timeline-stats.json?v=hbl-115');
  if (!response.ok) throw new Error('Spielverlaufsdaten sind nicht verfügbar.');
  return response.json();
}

const escape = value => String(value).replace(/[&<>"']/g, char => ({
  '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
})[char]);
const displayName = value => value?.split(', ').reverse().join(' ') || 'Unbekannt';

const format = new Intl.NumberFormat('de-DE', {maximumFractionDigits: 2});

function performanceCurve(player, keeper) {
  const series = keeper ? [
    {label:'Paraden', values:player.phaseSaves, color:'#157839'}
  ] : [
    {label:'Torbeteiligungen', values:player.phaseGoals.map((goals,i)=>goals+player.phaseAssists[i]), color:'#157839'},
    {label:'Tore', values:player.phaseGoals, color:'#1466aa'},
    {label:'Assists', values:player.phaseAssists, color:'#8a4905'},
    {label:'Würfe', values:player.phaseShots, color:'#605878'}
  ];
  if (!player.games || series.some(line=>!line.values)) return '';
  const strongest = Math.max(...series[0].values);
  const intervals = Array.from({length:6}, (_,i)=>`${i*10}–${(i+1)*10}`);
  const peaks = strongest ? intervals.filter((_,i)=>series[0].values[i]===strongest) : [];
  const maximum = Math.max(1,...series.flatMap(line=>line.values.map(count=>count/player.games)));
  const x = i => 44+i*48;
  const y = value => 80-60*(value/player.games)/maximum;
  const chart = ({label,values,color}) => `<figure class="phase-chart">
    <figcaption>${label}</figcaption>
    <svg viewBox="0 0 300 105" role="img" aria-label="${label} je Spiel in sechs Zehn-Minuten-Abschnitten">
      ${[0,.5,1].map(f=>`<path d="M36 ${80-60*f}H288" stroke="currentColor" opacity=".2"/><text x="31" y="${84-60*f}" text-anchor="end">${format.format(maximum*f)}</text>`).join('')}
      ${peaks.map(phase=>`<rect x="${x(intervals.indexOf(phase))-16}" y="6" width="32" height="75" fill="#d5ebdd"/>`).join('')}
      <polyline points="${values.map((v,i)=>`${x(i)},${y(v)}`).join(' ')}" fill="none" stroke="${color}" stroke-width="2.5"/>
      ${values.map((value,i)=>`<circle cx="${x(i)}" cy="${y(value)}" r="3" fill="${color}"/><text x="${x(i)}" y="${y(value)-6}" text-anchor="middle">${format.format(value/player.games)}</text>`).join('')}
      ${intervals.map((phase,i)=>`<text x="${x(i)}" y="98" text-anchor="middle">${phase}</text>`).join('')}
    </svg>
  </figure>`;
  return `<h3>Performance nach Spielminute</h3>
    <p>${peaks.length ? `Stärkste Phase${peaks.length>1?'n':''} <strong>${peaks.join(', ')} Min.</strong> · ${format.format(strongest/player.games)} ${series[0].label} je erfasstem Spiel` : 'Keine erfassten '+series[0].label}</p>
    ${series.length===1?'<div class="phase-charts">'+chart(series[0])+'</div>':analysisViews(series.map(line=>[line.label,'<div class="phase-charts">'+chart(line)+'</div>']))}
    <p>Durchschnitt je erfasstem Spiel. ${keeper?'Die Kurve berücksichtigt die dem Torhüter zugeordneten Paraden.':'Torbeteiligungen sind Tore plus Assists.'} Die Werte sind auf die Spieluhr bezogen und berücksichtigen keine individuelle Einsatzzeit im Abschnitt.</p>
    <details><summary>Werte je Abschnitt</summary><table><thead><tr><th>Min.</th>${series.map(line=>`<th>${line.label}</th>`).join('')}</tr></thead><tbody>
    ${intervals.map((label,i)=>`<tr><td>${label}</td>${series.map(line=>`<td>${format.format(line.values[i]/player.games)}</td>`).join('')}</tr>`).join('')}</tbody></table></details>`;
}

export function playerTimeline(data, id, view='phases') {
  const player = data?.players[data.playerMap[id]];
  if (!player) return '';
  const types = Object.entries(player.goalTypes).sort((a,b)=>b[1]-a[1]);
  const keeper = player.goalkeeper || Object.keys(player.asKeeper).length > 0;
  const duels = Object.entries(keeper ? player.asKeeper : player.duels)
    .sort((a,b)=>b[1].saves-a[1].saves || b[1].goals-a[1].goals);
  if(view==='phases')return `<h2>Spielverlaufsanalyse</h2><div class="card" style="padding:1rem">
    <p>${player.games} erfasste Spiele · ${player.penaltiesWon} Siebenmeter herausgeholt · ${player.directTurnoverGoals} direkte Gegentore nach Ballverlust</p>
    ${performanceCurve(player, keeper)}
    <details><summary>Trefferarten</summary><ul>${types.map(([kind,count])=>`<li>${goalKinds[kind]} · ${count}</li>`).join('') || '<li>Keine erfassten Tore</li>'}</ul></details>
    </div>`;
  return `<h2>Werfer–Torwart-Duelle</h2><div class="card" style="padding:1rem">
    <details open><summary>Duellstatistik</summary><table class="player-duel-table"><thead><tr><th>${keeper?'Werfer':'Torwart'}</th><th>Paraden</th><th>Tore</th><th>Quote</th></tr></thead><tbody>
    ${duels.map(([id,{saves,goals}])=>`<tr><td>${escape(displayName(data.players[id]?.name))}</td><td>${saves}</td><td>${goals}</td><td>${(100*saves/(saves+goals)).toLocaleString('de-DE',{maximumFractionDigits:1})} %</td></tr>`).join('')}</tbody></table>
    <p>Basis der Quote sind dem Duell zugeordnete Tore und Paraden.</p></details></div>`;
}
