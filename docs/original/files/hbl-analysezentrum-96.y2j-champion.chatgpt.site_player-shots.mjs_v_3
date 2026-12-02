import {breakthroughCounts, breakthroughPercentage} from './breakthrough-stats.mjs';

const categories = [
  ['wing','Außen'], ['pivot','Kreis'], ['nineMetre','9 Meter'], ['fastBreak','Gegenstoß'],
  ['sevenMetre','Siebenmeter'], ['backCourt','Eigene Hälfte']
];
const format = new Intl.NumberFormat('de-DE',{maximumFractionDigits:1});
const valueText = value => Number.isFinite(value) ? format.format(value) : '–';
const pctText = value => Number.isFinite(value) ? format.format(value)+' %' : '–';

export function shotsFromRate(goals, rate, maximum) {
  if (!(goals>0 && rate>0)) return null;
  const shots = Math.round(100*goals/rate);
  return shots>=goals && (!Number.isFinite(maximum)||shots<=maximum) &&
    Math.abs(100*goals/shots-rate)<=0.00000501 ? shots : null;
}

export function playerShots(data, id, team, stats) {
  if (stats?.shots == null) return '';
  const rows = categories.map(([key,label])=>{
    const goals = stats?.[key+'GoalsScored'];
    const rate = stats?.[key+'ShootingAccuracy'];
    return [label,shotsFromRate(goals,rate,stats?.shots),goals,rate];
  });
  const breakthrough = breakthroughCounts(data,team,id);
  rows.push(["Durchbrüche", breakthrough?.attempts, breakthrough?.goals, breakthroughPercentage(breakthrough)]);
  return `<section class="profile-section shot-profile"><h2>Abschlüsse</h2>
    <h3>Würfe nach Abschlussart</h3><div class="table-scroll"><table><thead><tr><th>Abschlussart</th><th>Würfe</th><th>Tore</th><th>Quote</th></tr></thead><tbody>
    ${[['Gesamt',stats.shots,stats.goalsScored,stats.shootingAccuracy],...rows].map(([label,shots,goals,rate])=>`<tr><th scope="row">${label}</th><td>${valueText(shots)}</td><td>${valueText(goals)}</td><td>${pctText(rate)}</td></tr>`).join('')}</tbody></table></div>
    <p class="sub">Durchbrüche stammen aus den erfassten Spielberichten. Alle übrigen Zeilen zeigen HBL-Saisonwerte. Würfe je Kategorie sind aus Toren und Quote zurückgerechnet, sofern bestimmbar. Bei null Toren bleibt die Anzahl offen.</p>
    </section>`;
}
