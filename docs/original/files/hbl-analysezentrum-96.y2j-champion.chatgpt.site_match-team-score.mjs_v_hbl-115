import {teamPerformance, teamScoreMetrics} from './team-radar.mjs?v=hbl-115';

const terminal = new Set(['score_change','shot_saved','shot_off_target','shot_blocked','seven_m_missed','technical_ball_fault','technical_rule_fault']);
const ratio = (a,b) => Number.isFinite(a) && b>0 ? 100*a/b : null;

function timeoutResults(events) {
  const results = {home:{goals:0,known:0,total:0},away:{goals:0,known:0,total:0}};
  let side = null;
  for (const event of events) {
    if (['break_start','period_start','match_ended'].includes(event.type)) side = null;
    if (!results[event.competitor]) continue;
    if (event.type==='timeout') {
      side=event.competitor;
      results[side].total++;
    } else if (side && event.type==='steal' && event.competitor!==side) {
      results[side].known++;
      side=null;
    } else if (side && terminal.has(event.type)) {
      if (event.competitor===side) {
        results[side].known++;
        results[side].goals+=Number(event.type==='score_change');
      }
      side=null;
    }
  }
  return results;
}

export function matchTeamScores(raw, data) {
  const season=data?.timeline?.teams;
  if (!season) return null;
  const event=raw.sport_event;
  const round=event.sport_event_context.round.number;
  const players=new Map(Object.entries(data.timeline.playerMap||{}).map(([id,source])=>[source,id]));
  const timeouts=timeoutResults(raw.timeline);
  const clubsBySource=new Map(Object.entries(data.timeline.teamMap||{}).map(([id,source])=>[source,id]));
  const matchTeams=Object.fromEntries(event.competitors.map(team=>[team.qualifier,clubsBySource.get(team.id)]));
  const match=data.matches?.find(m=>m.spieltag===round && m.homeId===matchTeams.home && m.awayId===matchTeams.away &&
    m.anwurf_utc && Math.abs(Date.parse(m.anwurf_utc.slice(0,19)+'Z')-Date.parse(event.start_time))<3600000);
  const sides=raw.statistics.totals.competitors.map(team=>{
    const stats=team.statistics;
    const side=team.qualifier;
    const hpi=match?(team.players||[]).map(p=>data.hpiTrends?.[players.get(p.id)]?.find(([r])=>Number(r)===round)?.[1]).filter(Number.isFinite):[];
    const timeout=timeouts[side];
    return {id:team.id,side,games:1,timeout:timeout.total===0?{goals:0,known:1}:timeout,metrics:{
      shootPct:ratio(stats.goals_scored,stats.shots),assists:stats.assists,
      conceded:raw.sport_event_status[side==='home'?'away_score':'home_score'],
      savePct:ratio(stats.saves,stats.saves+stats.goals_conceded),steals:stats.steals,blocks:stats.blocks,
      errors:stats.technical_fouls,suspensions:stats.suspensions,
      hpi:hpi.length?hpi.reduce((sum,n)=>sum+n,0)/hpi.length:null
    }};
  });
  if (sides.length!==2 || sides.some(team=>!season[team.id])) return null;
  const clubs=Object.values(season);
  const keys=teamScoreMetrics.map(m=>m.key);
  const eligible=sides.flatMap(team=>[teamPerformance(team,clubs),teamPerformance(season[team.id],clubs)]);
  const common=keys.filter(key=>eligible.every(perf=>Number.isFinite(perf.parts.find(p=>p.key===key)?.rank)));
  const coverage=teamScoreMetrics.filter(m=>common.includes(m.key)).reduce((sum,m)=>sum+m.weight,0);
  if (coverage<75) return null;
  return {coverage,missing:teamScoreMetrics.filter(m=>!common.includes(m.key)).map(m=>m.label),
    scores:sides.map(team=>({
      side:team.side,
      score:teamPerformance(team,clubs,common).score,
      baseline:teamPerformance(season[team.id],clubs,common).score
    }))};
}
