// Team Score v2 je Spiel: wird im Datengenerator berechnet (scripts/team_score.py) und liegt in timeline-stats.json.
export function matchTeamScores(raw, data) {
  const ts=data?.timeline?.teamScores;
  const game=ts?.games?.[raw?.sport_event?.id];
  if (!game?.home || !game?.away) return null;
  return {
    method:ts.method,
    scores:['home','away'].map(side=>({side,score:game[side].score,baseline:game[side].season,parts:game[side].parts,values:game[side].values,partial:game[side].partial}))
  };
}

export const scoreParts = [
  ['offA','Angriff'],['defA','Abwehr'],['savePct','Paraden'],['tovRate','Ballverluste'],['stealRate','Ballgewinne'],['hpi','HPI']
];

export function teamScoreMethod(method) {
  if (!method) return '';
  const f=n=>String(Math.round(n*100)).replace('.',',');
  return `Der Team Score bewertet jede Mannschaft in jedem Spiel auf einer Skala von 50 bis 100, angelehnt an den HPI. Er setzt sich zusammen aus Toren je Angriff (30 %), Gegentoren je gegnerischem Angriff (30 %), HPI der eingesetzten Spieler (15 %), Paradenquote (10 %), Ballverlusten je Angriff (10 %) und Ballgewinnen je gegnerischem Angriff (5 %). Angriffe sind Würfe plus technische Fehler, damit schnelle und langsame Spiele vergleichbar sind. Angriff und Abwehr werden um die Stärke des Gegners bereinigt: Gegen eine starke Abwehr zählt ein Tor mehr, gegen einen schwachen Angriff ein verhindertes Tor weniger. Die Saisonwerte des Gegners werden dabei ohne das bewertete Spiel gebildet und nur zu dem Anteil berücksichtigt, der nach bisherigem Saisonverlauf verlässlich ist (derzeit ${f(method.opponentFactor.attack)} % bei der gegnerischen Abwehr, ${f(method.opponentFactor.defence)} % beim gegnerischen Angriff). Verglichen wird mit allen ${method.teamGames} Team-Spielen der Saison. Der Median der schwächsten 1 % ergibt 50, der Median der stärksten 1 % 100 Punkte; ein Spiel genau im Ligamittel aller Kennzahlen liegt bei etwa ${String(method.median).replace('.',',')} Punkten. Das Ergebnis selbst fließt nicht ein.`;
}
