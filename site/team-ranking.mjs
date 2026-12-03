import {teamPerformance} from './team-radar.mjs?v=hbl-115';

export function rankedTeams(data) {
  const clubs = Object.entries(data.teams);
  const peers = clubs.map(([,club])=>club);
  const teamIds = Object.fromEntries(Object.entries(data.teamMap).map(([id,source])=>[source,id]));
  const results = clubs.map(([source,club])=>({
    id:teamIds[source], name:club.name, games:club.games, score:data.teamScores?.teams?.[source]?.score ?? teamPerformance(club,peers).score
  })).sort((a,b)=>(b.score??-Infinity)-(a.score??-Infinity)||a.name.localeCompare(b.name,'de'));
  return results.map((result,i)=>{
    const previous=results[i-1];
    result.rank=Number.isFinite(result.score)?(previous && Math.abs(previous.score-result.score)<1e-9?previous.rank:i+1):null;
    return result;
  });
}
