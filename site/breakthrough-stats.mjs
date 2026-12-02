export const breakthroughLabels = {
  breakthroughGoals: 'Tore nach Durchbrüchen',
  breakthroughPct: 'Wurfquote nach Durchbrüchen'
};

export function breakthroughCounts(timeline, team, player, round) {
  const teamId = timeline?.teamMap?.[team];
  const playerId = timeline?.playerMap?.[player];
  const records = timeline?.breakthroughs;
  const bucket = round ? String(round) : 'season';
  return player ? records?.players[`${teamId}|${playerId}`]?.[bucket] : records?.teams[teamId]?.[bucket];
}

export const breakthroughPercentage = counts => counts?.attempts ? 100 * counts.goals / counts.attempts : null;

const number = new Intl.NumberFormat('de-DE', {maximumFractionDigits:1});
export const formatBreakthroughPercentage = value => Number.isFinite(value) ? number.format(value) + ' %' : '–';

export function breakthroughSummary(counts) {
  if (!counts) return '';
  return `<section class="profile-section breakthrough-section"><div class="section-heading"><h2>Durchbrüche</h2></div>
    <dl class="breakthrough-summary"><div><dt>Tore</dt><dd>${counts.goals}</dd></div>
      <div><dt>Würfe</dt><dd>${counts.attempts}</dd></div>
      <div><dt>Wurfquote</dt><dd>${formatBreakthroughPercentage(breakthroughPercentage(counts))}</dd></div></dl>
    <p>Basis sind die als Durchbruch markierten Würfe in den erfassten Spielberichten.</p>
  </section>`;
}
