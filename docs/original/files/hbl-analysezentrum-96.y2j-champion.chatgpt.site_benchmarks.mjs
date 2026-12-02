/** Position-specific descriptive benchmarks, not an overall player-quality model. */
export const TIERS=[{id:'elite',label:'Elite',color:'#2563b9',min:90},{id:'above',label:'Überdurchschnittlich',color:'#24744b',min:65},{id:'average',label:'Durchschnitt',color:'#a47c12',min:35},{id:'below',label:'Unterdurchschnittlich',color:'#b7631c',min:10},{id:'poor',label:'Schlecht',color:'#b33743',min:0}];
export const POSITIONS=['LW','LB','CB','RB','RW','P','G'];
export const POLICY={minGames:3,minMinutes:120,minRoundMinutes:15,minKeeperRoundMinutes:20,minPeers:12,ratePrior:20,thresholds:[10,35,65,90]};
const numeric=v=>typeof v==='number'&&Number.isFinite(v);
// Explicit addition avoids parsing malformed time strings or treating missing values as zero.
export function seconds(v){if(numeric(v))return v;const m=typeof v==='string'&&v.match(/^PT(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?$/);return m?m.slice(1).reduce((n,x,i)=>n+(+x||0)*[3600,60,1][i],0):null}
export function mean(xs){return xs.length?xs.reduce((a,b)=>a+b,0)/xs.length:null}
export function quantile(xs,p){if(!xs.length)return null;const a=[...xs].sort((a,b)=>a-b),i=(a.length-1)*p,l=Math.floor(i);return a[l]+(a[Math.min(l+1,a.length-1)]-a[l])*(i-l)}
export function midrank(value,peers,direction=1){if(!peers.length||!numeric(value))return null;const tol=1e-9*Math.max(1,Math.abs(value));let lower=0,tied=0;for(const p of peers){const diff=(value-p)*direction;if(Math.abs(value-p)<=tol)tied++;else if(diff>0)lower++}return 100*(lower+.5*tied)/peers.length}
export function tierFor(p){if(!numeric(p))return null;return TIERS.find(t=>p>=t.min)||TIERS.at(-1)}
export function normalizePosition(p){const names={'Goalkeeper':'G','Left Wing':'LW','Left Back':'LB','Centre Back':'CB','Center Back':'CB','Right Back':'RB','Right Wing':'RW','Pivot':'P','Line Player':'P'};return POSITIONS.includes(p)?p:(names[p]||null)}
const durationKeys=new Set(['timeOnPlayingField','timeBallPossession']);
const neutral=new Set(['games','shots','distanceTotal','timeOnPlayingField','timeBallPossession','timePlayedPerMatch','handballPerformanceIndex']);
const negative=new Set(['technicalFaults','twoMinuteSuspensions','yellowCards','redCards','blueCards']);
export function definition(metric,scope='field'){
 if(scope.startsWith('hpi-'))return {direction:['avg','last'].includes(metric)?1:null,kind:'plain',unit:metric==='matchdays'?'Spiele':'HPI',label:metric==='avg'?'Ø HPI':metric==='last'?'Letzter HPI':metric==='max'?'Bester HPI':'Spieltage',note:metric==='max'?'Saisonmaximum, keine verlässliche Gesamtnote; viele gleiche Höchstwerte.':metric==='last'?'Letzte Einzelspielleistung; die zugrunde liegenden Spieltage können verschieden sein.':metric==='avg'?'Normalisierter HPI im Positionsvergleich.':'Einsatz-/Stichprobenumfang, keine Leistungsnote.'};
 if(scope==='crunch')return {direction:metric==='avg'?1:null,kind:'plain',unit:metric==='index_matchdays'||metric==='matchdays'?'Spiele':'Punkte',label:metric==='avg'?'Ø Crunchtime':'Crunchtime-Kontext',note:metric==='avg'?'Mindestens drei gewertete Crunchtime-Spiele.':'Umfangs-/Summenwert, keine eigenständige Leistungsnote.'};
 let direction=neutral.has(metric)?null:negative.has(metric)||metric.includes('GoalsAgainst')?-1:1;
 if(metric==='timePlayedPerMatch')return {direction:null,kind:'invalid',unit:'',note:'Das Quellfeld enthält unplausible Nullen. Stattdessen ISO-Spielzeit verwenden.'};
 if(metric==='handballPerformanceIndex')return {direction:null,kind:'invalid',unit:'',note:'Andere HPI-Rohskala. Für Leistung den normalisierten HPI verwenden.'};
 if(metric.includes('Accuracy'))return {direction:1,kind:'rate',unit:'%',minAttempts:metric.includes('SevenMetre')||metric.startsWith('sevenMetre')?10:metric.startsWith('goalKeeper')?metric==='goalKeeperSaveAccuracy'?50:20:metric==='shootingAccuracy'||metric==='fieldShootingAccuracy'?30:15,note:'Quote nach 20 zusätzlichen Vergleichsversuchen zum Positionsmittel geglättet. Bewertung nur mit ausreichender tatsächlicher Versuchszahl.'};
 if(metric==='speedMax')return {direction:1,kind:'plain',unit:'Quelleneinheit',note:'Physischer Höchstwert im Positionsvergleich, keine Gesamtspielernote. Mehr Einsatzzeit bedeutet mehr Messgelegenheiten.'};
 if(metric==='goalKeeperShotsPerGoalsAgainst')return {direction:1,kind:'plain',unit:'Würfe/Gegentor',note:'Mehr Würfe je Gegentor sind günstiger.'};
 if(metric==='games')return {direction:null,kind:'plain',unit:'Spiele',note:'Einsatzanzahl/Stichprobengröße, keine Leistungsnote.'};
 if(durationKeys.has(metric))return {direction:null,kind:'duration',unit:'min',note:'Spielzeit/Ballbesitz sind Einsatz- oder Rollenmerkmale. Mehr ist nicht automatisch besser.'};
 return {direction,kind:'count',unit:metric==='distanceTotal'?'Quelleneinheit':'',note:metric==='distanceTotal'?'Laufumfang ist Belastung und Rollenprofil, kein eindeutiger Leistungsmaßstab.':metric==='shots'?'Wurfvolumen ist nicht automatisch Wurfeffizienz; Quote und Tore separat betrachten.':direction===-1?'Weniger ist bei dieser Kennzahl günstiger.':'Mehr ist bei dieser Einzelkennzahl günstiger. Kein Gesamturteil über die Person.'};
}
export function attempts(stats,metric){if(metric==='shootingAccuracy')return numeric(stats.shots)&&stats.shots>=0?stats.shots:null;if(metric==='goalKeeperSaveAccuracy'&&numeric(stats.goalKeeperShotsSaved)&&numeric(stats.goalKeeperGoalsAgainst))return stats.goalKeeperShotsSaved+stats.goalKeeperGoalsAgainst;
 const p=stats[metric];let success;if(metric.startsWith('goalKeeper'))success=stats[metric.replace('SaveAccuracy','ShotsSaved')];else success=stats[metric.replace('ShootingAccuracy','GoalsScored')];if(!numeric(p)||p<=0||p>100||!numeric(success)||success<0)return null;return success/(p/100)}
export function createBenchmarks(D){
 const roster=new Map(D.roster.map(x=>[x.team+'|'+x.player,x]));const cache=new Map;
 function position(row){return normalizePosition(row.position)||normalizePosition(roster.get(row.team+'|'+row.player)?.position)}
 function basisFor(metric,scope,basis){const def=definition(metric,scope);if(scope==='team')return def.kind==='count'||def.kind==='duration'?'game':'raw';if(def.kind==='duration'&&metric==='timeOnPlayingField')return 'game';return ['count','duration'].includes(def.kind)?basis:'raw'}
 function comparable(row,metric,{scope='field',basis='game'}={}){const def=definition(metric,scope),s=row.stats||{},raw=s[metric],b=basisFor(metric,scope,basis);if(def.kind==='invalid')return {raw,value:null,unit:'',reason:def.note};let v=def.kind==='duration'?seconds(raw):raw;
  if(!numeric(v))return {raw,value:null,unit:def.unit,reason:'Kein gültiger Wert vorhanden.'};if(def.kind==='rate'&&(v<0||v>100))return {raw,value:null,unit:def.unit,reason:'Ungültiger Prozentwert.'};if(def.kind==='duration')v/=60;
  let unit=def.unit;if(b==='game'){if(!numeric(s.games)||s.games<=0)return {raw,value:null,unit,reason:'Keine gültige Einsatzanzahl.'};v/=s.games;unit=(def.kind==='duration'?'min':def.unit?def.unit:'')+'/Spiel'}
  if(b==='minute'){const min=seconds(s.timeOnPlayingField);if(!numeric(min)||min<=0)return {raw,value:null,unit,reason:'Spielzeit nicht verfügbar.'};v*=3600/min;unit=(def.kind==='duration'?'min':def.unit?def.unit:'')+'/60 Min.'}
  return {raw,value:v,unit,attempts:def.kind==='rate'?attempts(s,metric):null,reason:null};
 }
 function eligible(row,metric,{scope='field',round=false,basis='game'}={}){const def=definition(metric,scope),s=row.stats||{};if(scope.startsWith('hpi-'))return (s.matchdays||0)>=(round?1:POLICY.minGames)?null:'Weniger als drei HPI-Spiele.';if(scope==='crunch')return (s.index_matchdays||0)>=3?null:'Weniger als drei gewertete Crunchtime-Spiele.';
  if(scope==='team'){if((s.games||0)<(round?1:POLICY.minGames))return 'Weniger als drei Teamspiele.'}
  else{if(!position(row))return 'Position nicht zuverlässig zugeordnet.';const min=(seconds(s.timeOnPlayingField)||0)/60;if(round){const gate=position(row)==='G'?POLICY.minKeeperRoundMinutes:POLICY.minRoundMinutes;if(D.meta?.hasMinutes===false&&(s.games||0)<1)return 'Kein Einsatz in diesem Spieltag.';if(D.meta?.hasMinutes!==false&&min<gate)return `Einzelspiel mit weniger als ${gate} Minuten.`}else if((s.games||0)<POLICY.minGames||(D.meta?.hasMinutes!==false&&min<POLICY.minMinutes))return 'Mindestens drei Spiele und 120 Minuten erforderlich.'}
  if(def.kind==='rate'){const a=attempts(s,metric);if(a===null)return 'Versuchszahl aus der Quelle nicht zuverlässig ableitbar.';const minimum=round?Math.min(def.minAttempts,5):def.minAttempts;if(a+1e-5<minimum)return `Nur ${Math.round(a)} Versuche; mindestens ${minimum} erforderlich.`}
  return null;
 }
 function sourceRows(scope){if(scope==='team')return D.team.map(r=>({...r,position:'TEAM'}));if(scope.startsWith('hpi-')){const key=scope.slice(4);return D.hpi.map(p=>({player:p.dc_id,team:p.team.dc_id,position:normalizePosition(p.position),stats:p[key]||{}}))}if(scope==='crunch')return D.crunch.map(p=>({player:p.dc_id,team:p.team.dc_id,position:normalizePosition(p.position),stats:p.crunchtime||{}}));return D[scope==='keeper'?'keeper':'field'].filter(r=>scope==='keeper'?position(r)==='G':true).map(r=>({...r,position:position(r)}))}
 function reference(metric,{scope='field',position:pos,basis='game'}={}){pos=scope==='team'?'TEAM':normalizePosition(pos);let key=[scope,pos,metric,basis].join('|');if(cache.has(key))return cache.get(key);const def=definition(metric,scope);const rows=sourceRows(scope).filter(r=>scope==='team'||position(r)===pos);let values=[];let excluded=0;
  for(const row of rows){const c=comparable(row,metric,{scope,basis});if(c.value===null||eligible(row,metric,{scope,basis})){excluded++;continue}values.push({...c,row})}
  const totalAttempts=values.reduce((n,c)=>n+(c.attempts||0),0),pooled=def.kind==='rate'&&totalAttempts>0?values.reduce((n,c)=>n+c.value/100*c.attempts,0)/totalAttempts:null;
  for(const c of values)c.effective=def.kind==='rate'?100*((c.value/100*c.attempts)+POLICY.ratePrior*pooled)/(c.attempts+POLICY.ratePrior):c.value;
  const scores=values.map(c=>c.effective),ref={scope,position:pos,metric,basis,unit:values[0]?.unit||def.unit,n:values.length,excluded,total:rows.length,mean:mean(values.map(c=>c.value)),median:quantile(values.map(c=>c.value),.5),pooled:pooled===null?null:pooled*100,effectiveMean:mean(scores),scores,quantiles:[.1,.35,.65,.9].map(p=>quantile(scores,p)),values,definition:def};cache.set(key,ref);return ref;
 }
 function assess(row,metric,{scope='field',basis='game',round=false}={}){const def=definition(metric,scope),c=comparable(row,metric,{scope,basis}),pos=scope==='team'?'TEAM':position(row),ref=reference(metric,{scope,basis,position:pos});let reason=c.reason||eligible(row,metric,{scope,round,basis});let delta=c.value===null||ref.mean===null?null:c.value-ref.mean,relative=delta===null||Math.abs(ref.mean)<1e-12?null:delta/Math.abs(ref.mean)*100;
  let effective=c.value;if(def.kind==='rate'&&numeric(c.attempts)&&numeric(ref.pooled))effective=100*((c.value/100*c.attempts)+POLICY.ratePrior*ref.pooled/100)/(c.attempts+POLICY.ratePrior);
  if(!reason&&ref.n<POLICY.minPeers)reason=`Nur ${ref.n} geeignete Vergleichswerte; mindestens ${POLICY.minPeers} erforderlich.`;
  const descriptive=def.direction===null;if(!reason&&descriptive)reason=def.note;const percentile=effective===null||!ref.scores.length?null:midrank(effective,ref.scores,def.direction||1);const tier=!reason&&!descriptive?tierFor(percentile):null;
  return {...c,scope,position:pos,definition:def,reference:ref,delta,relative,effective,percentile,tier,reason,descriptive,round};
 }
 return {position,comparable,eligible,sourceRows,reference,assess,definition,basisFor,clear:()=>cache.clear()};
}
