import {apiUrl} from './league.mjs';
import {breakthroughCounts,breakthroughPercentage} from './breakthrough-stats.mjs';
import {guideHTML,openExplanationDialog} from './metric-guide.mjs';
import {xgOf,preventedOf} from './xg-core.mjs';
import {createBenchmarks,seconds,midrank,tierFor,TIERS,POLICY} from './benchmarks.mjs';
export const COMMON=['totalGoals','hpiAvg','crunchAvg','goalsScored','shootingAccuracy','assists','technicalFaults','twoMinuteSuspensions','yellowCards','redCards'];
export function radarMetrics(position, hasTimeline = false, hasBreakthroughs = false, hasXg = false) {
 const performance = ['hpiAvg', 'crunchAvg'];
 const scoring = ['totalGoals', 'goalsScored', 'shootingAccuracy'];
 const field = ['fieldGoalsScored', 'fieldShootingAccuracy'];
 const seven = ['sevenMetreGoalsScored', 'sevenMetreShootingAccuracy'];
 const discipline = ['twoMinuteSuspensions', 'yellowCards', 'redCards'];
 if (position === 'G') {
  const saves = ['goalKeeperShotsSaved', 'goalKeeperSaveAccuracy',
   'goalKeeperFieldShotsSaved', 'goalKeeperFieldSaveAccuracy',
   'goalKeeperWingShotsSaved', 'goalKeeperWingSaveAccuracy',
   'goalKeeperPivotShotsSaved', 'goalKeeperPivotSaveAccuracy',
   'goalKeeperNineMetreShotsSaved', 'goalKeeperNineMetreSaveAccuracy',
   'goalKeeperSevenMetreShotsSaved', 'goalKeeperSevenMetreSaveAccuracy'];
  return [...performance, ...(hasXg ? ['xgPreventedTotal', 'xgPrevented'] : []), 'totalSaves', ...saves, ...scoring, 'assists', 'technicalFaults', ...discipline];
 }
 const positionShots = {
  LW: ['wingGoalsScored', 'wingShootingAccuracy'],
  P: ['pivotGoalsScored', 'pivotShootingAccuracy'],
  LB: ['nineMetreGoalsScored', 'nineMetreShootingAccuracy', 'backCourtGoalsScored', 'backCourtShootingAccuracy']
 };
 const shotMetrics = positionShots[{RW:'LW', CB:'LB', RB:'LB'}[position] || position];
 return [
  ...performance, ...scoring, ...(hasXg ? ['xgPer60', 'xgDiff'] : []),
  ...(shotMetrics ? [...field, ...shotMetrics] : []),
  ...(hasBreakthroughs ? ['breakthroughShots', 'breakthroughPct'] : []),
  ...(shotMetrics ? ['fastBreakGoalsScored'] : []),
  ...(shotMetrics ? seven : []), ...(hasTimeline ? ['penaltiesWon'] : []),
  'totalAssists', 'assists', ...(shotMetrics ? ['steals', 'blocks'] : []),
  'technicalFaults', ...(hasTimeline ? ['directTurnoverGoals'] : []), ...discipline
 ];
}
/** Radar eligibility deliberately depends only on valid values, known position and >=120 actual minutes. No shot-count or match-count gates. */
export function createRadarModel(D,opts={}){
 const round=opts.round||null;
 const B=createBenchmarks(D),cache=new Map,gameBasis=D.meta?.hasMinutes===false;
 const minFor=r=>round?(B.position(r)==='G'?POLICY.minKeeperRoundMinutes:POLICY.minRoundMinutes):POLICY.minMinutes;
 const eligible=r=>gameBasis?(r.stats?.games||0)>=(round?1:3):(seconds(r.stats?.timeOnPlayingField)||0)>=minFor(r)*60;
 // Spieltag: Sportradar-Spiel des Teams in dieser Runde (für Timeline-Werte)
 const roundGame=team=>{if(!round||!D.timeline)return null;const m=(D.matches||[]).find(x=>x.spieltag===round&&(x.homeId===team||x.awayId===team));if(!m)return null;const tm=D.timeline.teamMap||{};return D.timeline.reportMatches?.[tm[m.homeId]+'|'+tm[m.awayId]]||null};
 const timelineMetrics={penaltiesWon:{kind:'plain',unit:'pro erfasstem Spiel',direction:1},directTurnoverGoals:{kind:'plain',unit:'pro erfasstem Spiel',direction:-1}};
 const breakthroughMetrics={
  breakthroughShots:{kind:'plain',unit:'pro erfasstem Spiel',direction:1},
  breakthroughPct:{kind:'rate',unit:'%',direction:1}
 };
 const metrics=position=>{const list=radarMetrics(position,Boolean(D.timeline?.players),Boolean(D.timeline?.breakthroughs),Boolean(D.xgRates));return round?list.filter(k=>!['crunchAvg','totalSaves','xgPreventedTotal'].includes(k)).map(k=>k==='totalGoals'?'roundGoals':k==='totalAssists'?'roundAssists':k):list};
 const per=gameBasis?'pro Spiel':'/60 Min.',xgMetrics={xgPer60:{kind:'plain',unit:'xG '+per,direction:1},xgDiff:{kind:'plain',unit:'Tore − xG '+per,direction:1},xgPrevented:{kind:'plain',unit:'verhinderte Tore '+per,direction:1},xgPreventedTotal:{kind:'plain',unit:'verhinderte Tore gesamt',direction:1}};
 const special={...timelineMetrics,...breakthroughMetrics,...xgMetrics,totalGoals:{kind:'plain',unit:'Tore gesamt',direction:1},roundGoals:{kind:'plain',unit:'Tore im Spiel',direction:1},totalAssists:{kind:'plain',unit:'Assists gesamt',direction:1},totalSaves:{kind:'plain',unit:'Paraden gesamt',direction:1},roundAssists:{kind:'plain',unit:'Assists im Spiel',direction:1},hpiAvg:{kind:'plain',unit:'HPI',direction:1},crunchAvg:{kind:'plain',unit:'Punkte',direction:1}};
 const hpi=new Map(D.hpi.map(p=>[p.team.dc_id+'|'+p.dc_id,p.index?.avg])),crunch=new Map(D.crunch.map(p=>[p.team.dc_id+'|'+p.dc_id,p.crunchtime?.avg]));
 function rows(metric,scope){
  return B.sourceRows(scope).map(row=>{
   if(!special[metric])return row;
   let value;
   if(xgMetrics[metric]){
    const st=row.stats||{},base=gameBasis?(st.games||0):(seconds(st.timeOnPlayingField)||0)/3600;
    const raw=metric==='xgPrevented'||metric==='xgPreventedTotal'?preventedOf(st,D.xgRates):xgOf(st,D.xgRates);
    value=metric==='xgPreventedTotal'?(raw==null?null:raw):raw==null||!base?null:(metric==='xgDiff'?(Number(st.goalsScored)||0)-raw:raw)/base;
   }else if(breakthroughMetrics[metric]){
    const counts=breakthroughCounts(D.timeline,row.team,row.player,round||undefined);
    value=metric==='breakthroughPct'?breakthroughPercentage(counts):counts?.games?counts.attempts/counts.games:null;
   }else if(timelineMetrics[metric]){
    const record=D.timeline?.players[D.timeline.playerMap[row.player]];
    if(round){const g=roundGame(row.team),bg=g&&record?.byGame?.[g];value=bg?bg[metric]:null}
    else value=record?.games?record[metric]/record.games:null;
   }else{
    const key=row.team+'|'+row.player;
    value=metric==='totalSaves'?row.stats.goalKeeperShotsSaved:metric==='totalGoals'||metric==='roundGoals'?row.stats.goalsScored:metric==='totalAssists'||metric==='roundAssists'?row.stats.assists:metric==='hpiAvg'?hpi.get(key):crunch.get(key);
   }
   return {...row,stats:{...row.stats,[metric]:value}};
  });
 }
 function comparable(row,metric,scope){if(!special[metric])return B.comparable(row,metric,{scope,basis:gameBasis?'game':'minute'});const value=row.stats[metric];return {raw:value,value:Number.isFinite(value)?value:null,unit:special[metric].unit,reason:Number.isFinite(value)?null:'Kein gültiger Wert vorhanden.'}}
 function reference(metric,scope,pos){const key=[metric,scope,pos].join('|');if(cache.has(key))return cache.get(key);const values=rows(metric,scope).filter(r=>B.position(r)===pos&&eligible(r)).map(r=>comparable(r,metric,scope).value).filter(v=>Number.isFinite(v));const mean=values.length?values.reduce((s,v)=>s+v,0)/values.length:null,sd=values.length>1?Math.sqrt(values.reduce((s,v)=>s+(v-mean)**2,0)/(values.length-1)):0;const ref={n:values.length,values,mean,sd};cache.set(key,ref);return ref}
 function assess(info,metric){const scope=metric.startsWith('goalKeeper')||['xgPrevented','xgPreventedTotal','totalSaves'].includes(metric)?'keeper':'field',row=rows(metric,scope).find(r=>r.player===info.player&&r.team===info.team)||{...info,stats:{}},position=B.position({...row,position:info.position}),c=comparable(row,metric,scope),def=special[metric]||B.definition(metric,scope),ref=reference(metric,scope,position),minutes=(seconds(row.stats?.timeOnPlayingField)||0)/60;
 let reason=c.reason||(!eligible(row)&&!(info.showShortAppearance&&minutes>0)?(gameBasis?'Weniger als drei Einsätze.':`Nur ${Math.round(minutes)} Minuten; mindestens ${minFor(row)} erforderlich.`):!position?'Position unbekannt.':!ref.n?'Keine gültigen Positionsvergleichswerte.':null);const percentile=reason?null:midrank(c.value,ref.values,def.direction||1);return {...c,metric,scope,position,minutes,definition:def,reference:ref,percentile,tier:reason?null:tierFor(percentile),reason};}
 return {assess,metrics,reference,round,player:info=>metrics(info.position).map(k=>assess(info,k))};
}
const BREAKTHROUGH_GUIDES={
 roundAssists:'Anzahl der Assists (Torvorlagen) in diesem Spiel, nicht auf die Einsatzzeit umgerechnet. Die Achse „Assists /60“ zeigt dieselben Vorlagen hochgerechnet auf 60 Minuten Einsatzzeit.',
 totalAssists:'Anzahl der Assists (Torvorlagen) in der gesamten Saison bzw. im gewählten Spiel, nicht auf die Einsatzzeit umgerechnet. Die Achse „Assists /60“ zeigt dieselben Vorlagen hochgerechnet auf 60 Minuten Einsatzzeit.',
 xgPer60:'Expected Goals: erwartete Tore aus den eigenen Würfen. Jeder Wurf zählt mit der Trefferquote seiner Abschlussart (Außen, Rückraum, Kreis, Gegenstoß, Durchbruch/sonstige, Fernwurf, 7 m), geglättet über die laufende und die drei vorherigen Spielzeiten. Der Wert zeigt, wie viele und wie gute Chancen ein Spieler bekommt.',
 xgDiff:'Tore minus Expected Goals: wie viele Tore ein Spieler mehr (oder weniger) erzielt, als ein Ligaspieler mit denselben Abschlussarten erwarten ließe. Positiv = überdurchschnittliche Chancenverwertung.',
 xgPrevented:'Verhinderte Tore: erwartete Gegentore minus tatsächliche Gegentore. Erwartet = Würfe aufs Tor je Abschlussart × Ligaquote dieser Abschlussart (inkl. 7 m), geglättet über die laufende und die drei vorherigen Spielzeiten. Positiv = der Torhüter hält mehr, als bei diesen Würfen zu erwarten war.',
 breakthroughShots:'Anzahl der als Durchbruch markierten Würfe je erfasstem Spiel für diesen Verein. Der Vergleich zeigt das Wurfvolumen.',
 breakthroughPct:'Tore geteilt durch die als Durchbruch markierten Würfe. Ohne erfassten Durchbruchwurf bleibt die Quote leer.'
};
const NAMES={xgPer60:['xG'],xgDiff:['Tore − xG'],xgPrevented:['Tore verhindert /60'],xgPreventedTotal:['Tore verhindert gesamt'],totalSaves:['Paraden gesamt'],breakthroughShots:['Durchbruchwürfe','pro Spiel'],breakthroughPct:['Durchbruch-','wurfquote'],penaltiesWon:['7 m herausgeholt','pro Spiel ↑'],directTurnoverGoals:['Ballverlust → Gegentor','pro Spiel ↓'],totalGoals:['Tore gesamt','Saison'],roundGoals:['Tore','im Spiel'],hpiAvg:['Ø HPI'],crunchAvg:['Ø Crunchtime'],goalsScored:['Tore /60'],shootingAccuracy:['Wurfquote'],assists:['Assists /60'],totalAssists:['Assists gesamt','Saison'],roundAssists:['Assists','im Spiel'],technicalFaults:['Technische','Fehler ↓'],twoMinuteSuspensions:['Zeitstrafen ↓'],yellowCards:['Gelbe Karten ↓'],redCards:['Rote Karten ↓'],sevenMetreGoalsScored:['7m-Tore'],sevenMetreShootingAccuracy:['7m-Wurfquote'],wingGoalsScored:['Außentore'],wingShootingAccuracy:['Außen-','wurfquote'],fieldGoalsScored:['Feldwurftore'],fieldShootingAccuracy:['Feldwurfquote'],fastBreakGoalsScored:['Tempogegenstoß-','tore'],steals:['Steals'],blocks:['Blocks'],nineMetreGoalsScored:['9m-Tore'],nineMetreShootingAccuracy:['9m-Wurfquote'],backCourtGoalsScored:['Rückraumtore'],backCourtShootingAccuracy:['Rückraum-','wurfquote'],pivotGoalsScored:['Kreistore'],pivotShootingAccuracy:['Kreiswurfquote'],goalKeeperShotsSaved:['Paraden'],goalKeeperSaveAccuracy:['Paradenquote'],goalKeeperSevenMetreShotsSaved:['7m-Paraden'],goalKeeperSevenMetreSaveAccuracy:['7m-Paraden-','quote'],goalKeeperNineMetreShotsSaved:['9m-Paraden'],goalKeeperNineMetreSaveAccuracy:['9m-Paraden-','quote'],goalKeeperWingShotsSaved:['Außenparaden'],goalKeeperWingSaveAccuracy:['Außenparaden-','quote'],goalKeeperPivotShotsSaved:['Kreisparaden'],goalKeeperPivotSaveAccuracy:['Kreisparaden-','quote'],goalKeeperFieldShotsSaved:['Feldwurfparaden'],goalKeeperFieldSaveAccuracy:['Feldwurfparaden-','quote']};
const RADIAL_LABELS={
 xgPer60:['Expected','Goals (xG)'],
 xgDiff:['Tore','− xG'],
 xgPrevented:['Tore verhindert','/60 Min.'],
 xgPreventedTotal:['Tore verhindert','gesamt'],
 totalSaves:['Paraden','gesamt'],
 goalKeeperShotsSaved:['Paraden','/60 Min.'],
 breakthroughShots:['Durchbruch-','würfe / Spiel'],
 penaltiesWon:['7 m','herausgeholt','pro Spiel ↑'],
 directTurnoverGoals:['Ballverlust','→ Gegentor','pro Spiel ↓'],
 totalGoals:['Tore gesamt','Saison'],
 assists:['Assists','/60 Min.'],
 totalAssists:['Assists','gesamt'],
 roundAssists:['Assists','im Spiel'],
 crunchAvg:['Ø Crunch-','time'],
 twoMinuteSuspensions:['Zeitstrafen','↓'],
 yellowCards:['Gelbe','Karten ↓'],
 redCards:['Rote','Karten ↓'],
 sevenMetreShootingAccuracy:['7 m','Wurfquote'],
 fieldGoalsScored:['Feldwurf-','tore'],
 fieldShootingAccuracy:['Feldwurf-','quote'],
 fastBreakGoalsScored:['Tempo-','gegenstoß-','tore'],
 nineMetreShootingAccuracy:['9 m','Wurfquote'],
 backCourtGoalsScored:['Rückraum-','tore'],
 pivotShootingAccuracy:['Kreiswurf-','quote'],
 goalKeeperSaveAccuracy:['Paraden-','quote'],
 goalKeeperSevenMetreShotsSaved:['7 m','Paraden'],
 goalKeeperSevenMetreSaveAccuracy:['7 m','Paraden-','quote'],
 goalKeeperNineMetreShotsSaved:['9 m','Paraden'],
 goalKeeperNineMetreSaveAccuracy:['9 m','Paraden-','quote'],
 goalKeeperWingShotsSaved:['Außen-','paraden'],
 goalKeeperWingSaveAccuracy:['Außen-','paradenquote'],
 goalKeeperPivotShotsSaved:['Kreis-','paraden'],
 goalKeeperPivotSaveAccuracy:['Kreis-','paradenquote'],
 goalKeeperFieldShotsSaved:['Feldwurf-','paraden'],
 goalKeeperFieldSaveAccuracy:['Feldwurf-','paradenquote']
};
const E=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const fmt=v=>v==null?'–':new Intl.NumberFormat('de-DE',{maximumFractionDigits:2}).format(v);
const pt=(r,a)=>[600+r*Math.cos(a),660+r*Math.sin(a)],xy=p=>p.map(n=>n.toFixed(2)).join(' ');
const arc=(r,a,b)=>`M ${xy(pt(r,a))} A ${r} ${r} 0 ${b-a>Math.PI?1:0} 1 ${xy(pt(r,b))}`;
const wedge=(r0,r1,a,b)=>`M ${xy(pt(r0,a))} L ${xy(pt(r1,a))} A ${r1} ${r1} 0 0 1 ${xy(pt(r1,b))} L ${xy(pt(r0,b))} A ${r0} ${r0} 0 0 0 ${xy(pt(r0,a))} Z`;
export function radarSVG(data){const {name,teamName,positionLabel,minutes,assessments,logo,updatedAt,gameBasis=false,games,leagueName='Opel HBL'}=data,n=assessments.length,step=Math.PI*2/(n+1),start=-Math.PI/2+step,inner=165,rad=p=>inner+255*p/100,valid=assessments.filter(a=>a.tier).length;
 let svg=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 ${data.compact?1180:1330}" role="img" aria-label="${E(name)}: Positionsradar, ${valid} von ${n} Kennzahlen bewertbar"><rect width="1200" height="1330" fill="#ffffff"/><g font-family="Arial, Helvetica, sans-serif" fill="#3c3c3c"><text x="600" y="48" text-anchor="middle" font-size="31" font-weight="700">${E(name)}</text><text x="600" y="82" text-anchor="middle" font-size="21">${E(teamName)} · ${E(positionLabel)} · ${fmt(minutes)} Minuten</text><text x="600" y="118" text-anchor="middle" font-size="25" font-weight="700">${E(data.season||'2026/27')} · Positionsränge &amp; Leistungswerte</text><text x="600" y="148" text-anchor="middle" font-size="18">Mengen /60 Min. · Quoten % · ${data.round?'Werte dieses Spieltags':'Saisonwerte &amp; Indizes separat'} · ${valid}/${n} Kennzahlen bewertbar · ${data.round?'Vergleich: gleiche Position, nur dieser Spieltag':'Vergleichsgruppe ≥ 120 Minuten'}</text>`;
 for(let p=0;p<=100;p+=20)svg+=`<path d="${arc(rad(p),start-step*.4,start+(n-1)*step+step*.4)}" fill="none" stroke="#c6c6c6" stroke-width="1.6"/><text x="600" y="${660-rad(p)+6}" text-anchor="middle" font-size="18">${p}</text>`;
 assessments.forEach((a,i)=>{const angle=start+i*step,beg=angle-step*.43,end=angle+step*.43,color=a.tier?.color||'#8d8d8d',available=!!a.tier,r=rad(available?a.percentile:0),labels=NAMES[a.metric]||[a.metric],ref=a.reference;
 svg+=`<g ${data.guideId?`class="radar-axis" role="button" tabindex="0" data-radar-guide="${E(data.guideId)}" data-radar-metric="${E(a.metric)}" aria-label="${E(labels.join(' '))} erklären"`:""}><title>${E(labels.join(' ')+': '+fmt(a.value)+(' '+a.unit)+' · '+(available?a.tier.label+' · P'+fmt(a.percentile):a.reason)+' · Positionsmittel '+fmt(ref.mean)+' · n='+ref.n)}</title>`;
 if(available){svg+=`<path d="${wedge(inner,Math.max(inner+.5,r),beg,end)}" fill="${color}" fill-opacity=".20" stroke="${color}" stroke-width="2"/>`;for(const [v,c] of [[ref.mean,'#1f1f1f'],[ref.mean-.5*ref.sd,color],[ref.mean+.5*ref.sd,color]]){const p=midrank(v,ref.values,a.definition.direction||1);svg+=`<path d="${arc(rad(p),angle-step*.24,angle+step*.24)}" fill="none" stroke="${c}" stroke-width="3" stroke-dasharray="3 5"/>`}}else svg+=`<path d="${arc(inner+12,beg,end)}" fill="none" stroke="#b9b9b9" stroke-width="3" stroke-dasharray="4 5"/>`;
 const lines=RADIAL_LABELS[a.metric]||labels;
 const labelPoint=pt(488,angle),rotation=angle*180/Math.PI+90,flip=rotation>90&&rotation<270?180:0;
 const maxLineWidth=Math.min(110,Math.floor(2*447*Math.tan(step*.43)));
 svg+=`<text class="radar-label" transform="translate(${xy(labelPoint)}) rotate(${rotation+flip})" text-anchor="middle" fill="${color}" font-size="19" font-weight="600">${lines.map((line,j)=>{
  const width=line.length>=10?`textLength="${maxLineWidth}" lengthAdjust="spacingAndGlyphs"`:'';
  return `<tspan x="0" dy="${j?21:-(lines.length-1)*10.5}" ${width}>${E(line)}</tspan>`;
 }).join('')}</text>`;
 const bp=pt(available?Math.max(inner+26,r-18):inner+34,angle),value=available?fmt(a.value)+(a.definition.kind==='rate'?'%':''):'–',w=Math.max(48,value.length*12+18);svg+=`<rect x="${bp[0]-w/2}" y="${bp[1]-15}" width="${w}" height="30" rx="5" fill="${available?color:'#e4e4e4'}" stroke="#fcfaf6"/><text x="${bp[0]}" y="${bp[1]+7}" fill="${available?'#fff':'#6a6a6a'}" text-anchor="middle" font-size="20">${E(value)}</text></g>`;
 });
 if(logo)svg+=`<image href="${E(logo)}" x="515" y="575" width="170" height="170" preserveAspectRatio="xMidYMid meet"/>`;
 svg+=`<text x="600" y="780" text-anchor="middle" font-size="16">Vergleich je genauer Position</text><text x="600" y="804" text-anchor="middle" font-size="15">${E(positionLabel)}</text><text x="54" y="1190" font-size="18">Balken = günstiger Perzentilrang · Mengen /60 Min. · Quoten % · Tore gesamt = Saison</text><text x="54" y="1218" font-size="17">↓ Weniger ist besser · Schwarz: Positionsmittel · Farbig gepunktet: ± 0,5 Standardabweichungen</text><text x="54" y="1246" font-size="17">Ø HPI und Ø Crunchtime auf Originalskala · Mindestens 120 Minuten · Keine Mindestversuche.</text><text x="54" y="1274" font-size="17">Grau = Minuten fehlen, Position unbekannt oder Wert fehlt. Quelle: Opel HBL · Stand ${new Date(updatedAt||'2026-11-14').toLocaleDateString('de-DE')}</text>`;
 TIERS.forEach((t,i)=>{const x=54+i*225;svg+=`<circle cx="${x+5}" cy="1301" r="5" fill="${t.color}"/><text x="${x+17}" y="1307" font-size="15" fill="${t.color}">${E(t.label)}</text>`});const output=svg+'</g></svg>';return gameBasis?output.replaceAll('Tore /60','Tore /Spiel').replaceAll('Assists /60','Assists /Spiel').replaceAll('/60 Min.','/Spiel').replaceAll('Mengen /60 Min.','Mengen /Spiel').replaceAll('Vergleichsgruppe ≥ 120 Minuten','Mindestens 3 Einsätze').replaceAll('Mindestens 120 Minuten','Mindestens 3 Einsätze').replaceAll(fmt(minutes)+' Minuten',fmt(games)+' Einsätze · Spielzeitbasis unvollständig').replaceAll('Quelle: Opel HBL','Quelle: '+E(leagueName)):output;
}
export function createPlayerRadar(ctx){const model=createRadarModel(ctx.D),registry=new Map,bases=new Map,roundModels=new Map,roundFiles=new Map;let uid=0;
 const loadRoundFile=n=>{if(!roundFiles.has(n))roundFiles.set(n,fetch(apiUrl('/api/data?file=round-'+n+'.json')).then(r=>{if(!r.ok)throw Error('Spieltag nicht verfügbar');return r.json()}).catch(e=>{roundFiles.delete(n);throw e}));return roundFiles.get(n)};
 const roundModel=(n,rd)=>{if(!roundModels.has(n))roundModels.set(n,createRadarModel({...ctx.D,field:rd.field||[],keeper:rd.keeper||[],hpi:rd.hpi||[],crunch:[]},{round:n}));return roundModels.get(n)};
 const teamName=id=>ctx.D.teams?.find(t=>t.id===id)?.name||'';
 const periods=team=>(ctx.D.matches||[]).filter(m=>m.status==='CONFIRMED'&&(m.homeId===team||m.awayId===team)&&(ctx.D.rounds||[]).includes(m.spieltag)).sort((a,b)=>b.spieltag-a.spieltag).map(m=>{const home=m.homeId===team,opp=teamName(home?m.awayId:m.homeId),score=home?m.heimtore+':'+m.auswaertstore:m.auswaertstore+':'+m.heimtore;return [m.spieltag,`${m.spieltag}. Spieltag · ${home?'vs':'bei'} ${opp} (${score})`]});
 function makeData(info,mdl,id){return {...info,guideId:id,gameBasis:ctx.D.meta?.hasMinutes===false,games:info.stats?.games,leagueName:ctx.D.meta.leagueName||'Opel HBL',updatedAt:ctx.D.meta.abruf_utc,minutes:(seconds(info.stats?.timeOnPlayingField)||0)/60,assessments:mdl.player(info),logo:`assets/crests/${info.team}.png`}}
 function valueTable(data){return `<div class="table-scroll"><table><thead><tr><th>Kennzahl</th><th>Wert</th><th>Positions-Ø</th><th>n</th><th>Rang / Hinweis</th></tr></thead><tbody>${data.assessments.map(a=>`<tr><td>${E((NAMES[a.metric]||[a.metric]).join(' '))}</td><td>${fmt(a.value)} ${E(a.unit)}</td><td>${fmt(a.reference.mean)}</td><td>${a.reference.n}</td><td>${a.tier?E(a.tier.label)+' · P'+fmt(a.percentile):E(a.reason)}</td></tr>`).join('')}</tbody></table></div>`}
 function render(info){const id=String(++uid),data=makeData(info,model,id);registry.set(id,data);bases.set(id,info);const per=periods(info.team);return `<section class="player-radar"><div class="radar-toolbar"><div><h3>Positionsradar</h3><p>${data.gameBasis?'Mengen /Spiel (Spielzeit fehlt)':'Mengen /60'} · Quoten % · Saisontore · Ø HPI · Ø Crunchtime</p></div><div class="radar-actions">${per.length?`<label class="radar-period"><span>Zeitraum</span><select data-radar-period="${id}"><option value="season">Gesamte Saison</option>${per.map(([n,l])=>`<option value="${n}">${E(l)}</option>`).join('')}</select></label>`:''}<button class="btn light small" data-radar-open="${id}">Vergrößern &amp; Export</button></div></div><p class="radar-period-note" data-radar-note="${id}" hidden></p><details class="radar-reading"><summary>ⓘ Radar verstehen</summary><div><p>Weiter außen bedeutet einen günstigeren Rang unter Spielern derselben Position und Liga. Die Zahl im Balken ist der tatsächliche Wert, nicht der Rang. Bei Fehlern und Karten ist weniger günstiger.</p><p>Schwarz gepunktet: Positionsdurchschnitt. Farbig gepunktet: typische Streuung (± 0,5 Standardabweichungen), kein Prognosebereich. Grau: Wert oder geeignete Datenbasis fehlt. <b>Eine Achse anklicken oder mit Tab und Enter auswählen, um sie zu erklären.</b></p></div></details>${info.showShortAppearance&&data.minutes>0&&data.minutes<POLICY.minMinutes?`<p class="radar-note">Geringe Einsatzzeit (${fmt(data.minutes)} Minuten). Die Werte pro 60 Minuten können stark schwanken. Vergleichsgruppe: gleiche Position, mindestens ${POLICY.minMinutes} Minuten.</p>`:''}<div class="radar-graphic">${radarSVG({...data,compact:true})}</div><details class="radar-values"><summary>Alle Radarwerte &amp; Datenbasis</summary>${valueTable(data)}</details><details class="radar-method"><summary>Methodik und Datenbasis</summary><p class="radar-note">${data.gameBasis?'Die Spielzeiten sind für diese Saison unvollständig. Mengen werden pro Einsatz berechnet. Vergleich ab drei Einsätzen innerhalb derselben Liga und Saison. ':''}Tore gesamt ist die Saisonanzahl für diese Teamzuordnung und hängt auch von der Einsatzzeit ab. HPI und Crunchtime sind die gelieferten Durchschnittsindizes, ohne Umrechnung auf 60 Minuten. ${data.gameBasis?'Mindestens drei Saison-Einsätze sind für diesen Radarvergleich erforderlich.':'Nur die Spielzeit entscheidet über die Mindestdatenbasis.'} xG, Tore − xG und verhinderte Tore (Torhüter) werden wie Mengen auf 60 Minuten umgerechnet; die Trefferquoten je Abschlussart stammen aus der laufenden und den drei vorherigen Spielzeiten. Durchbruchwürfe sind Mengen je erfasstem Spiel. Die Durchbruchquote verwendet nur die als Durchbruch markierten Würfe. Vorhandene Quoten werden ohne Mindestversuche und ohne Glättung verglichen. Kleine Versuchszahlen können starke Ausschläge verursachen. Fehlende Werte werden nicht als 0 ergänzt. Fehler und Karten: weniger ist günstiger. „Feldwürfe Quote“ ist als Feldwurftore neben der Feldwurfquote umgesetzt.</p></details></section>`}
 async function exportChart(data,format){try{const response=await fetch(data.logo);if(!response.ok)throw Error('Wappen nicht verfügbar');const logoBlob=await response.blob(),logo=await new Promise((resolve,reject)=>{const r=new FileReader;r.onload=()=>resolve(r.result);r.onerror=reject;r.readAsDataURL(logoBlob)}),blob=new Blob([radarSVG({...data,logo})],{type:'image/svg+xml;charset=utf-8'});let output=blob;
 if(format==='png'){const u=URL.createObjectURL(blob);try{const image=new Image;await new Promise((res,rej)=>{image.onload=res;image.onerror=rej;image.src=u});const canvas=document.createElement('canvas');canvas.width=1800;canvas.height=1995;canvas.getContext('2d').drawImage(image,0,0,1800,1995);output=await new Promise(res=>canvas.toBlob(res,'image/png'));if(!output)throw Error('PNG konnte nicht erstellt werden')}finally{URL.revokeObjectURL(u)}}const url=URL.createObjectURL(output),a=document.createElement('a');a.href=url;a.download='HBL_Radar_'+data.name.replace(/[^\p{L}\p{N}]+/gu,'_')+'_'+(data.season||'2026/27').replace('/','-')+'.'+format;a.click();setTimeout(()=>URL.revokeObjectURL(url),1500);ctx.toast('Radar exportiert.')}catch(e){ctx.toast('Export fehlgeschlagen: '+e.message)}}
 function open(id){const data=registry.get(id);if(!data)return;document.querySelector('.radar-dialog')?.remove();const dialog=document.createElement('dialog');dialog.className='radar-dialog';dialog.setAttribute('aria-label',data.name+' · Positionsradar');dialog.innerHTML=`<div class="radar-modal-bar"><strong>${E(data.name)} · Positionsradar</strong><div><button class="btn light small" data-radar-zoom>Detailgröße</button><button class="btn light small" data-radar-export="png">PNG herunterladen</button><button class="btn light small" data-radar-export="svg">SVG herunterladen</button><button class="btn light small" data-radar-close aria-label="Radar schließen">Schließen ×</button></div></div><div class="radar-modal-content">${radarSVG(data)}${valueTable(data)}<p>Vergleichsgruppe: gleiche genaue Position ${data.gameBasis?'dieser Liga mit mindestens drei Einsätzen; Werte pro Spiel, keine Pro-60-Werte.':'mit mindestens 120 Minuten.'} Je Kennzahl wird n ausgewiesen; fehlende Werte sind ausgeschlossen. Keine Mindestversuche und keine Quotenglättung im Radar. Kleine Versuchszahlen können extreme Ränge erzeugen. Mittel und ±0,5 Standardabweichungen beschreiben die Verteilung, keine Konfidenzintervalle. Die strengere Einordnung in den übrigen Statistikansichten kann vom Radar abweichen.</p></div>`;document.body.append(dialog);dialog.querySelector('[data-radar-close]').onclick=()=>dialog.close();dialog.querySelector('[data-radar-zoom]').onclick=e=>{let zoom=dialog.classList.toggle('radar-zoom');e.target.textContent=zoom?'Grafik einpassen':'Detailgröße'};dialog.querySelectorAll('[data-radar-export]').forEach(el=>el.onclick=()=>exportChart(data,el.dataset.radarExport));dialog.addEventListener('close',()=>dialog.remove());bindAxes(dialog);dialog.showModal()}
 function bindAxes(root){root.querySelectorAll('[data-radar-metric]').forEach(el=>{const show=()=>{const data=registry.get(el.dataset.radarGuide),a=data?.assessments.find(a=>a.metric===el.dataset.radarMetric);if(!a)return;const scope=a.metric==='hpiAvg'?'hpi-index':a.metric==='crunchAvg'?'crunch':a.scope;openExplanationDialog(`<h2 id="detail-title">${E((NAMES[a.metric]||[a.metric]).join(' '))}</h2>${BREAKTHROUGH_GUIDES[a.metric]?`<p>${BREAKTHROUGH_GUIDES[a.metric]}</p>`:guideHTML(a.metric,scope)}<div class="notice"><b>Dieser Radarwert:</b> ${fmt(a.value)} ${E(a.unit)}<br>Positionsdurchschnitt: ${fmt(a.reference.mean)} ${E(a.unit)} · ${a.reference.n} geeignete Vergleichswerte in ${E(data.leagueName)}.<br>${a.tier?E(a.tier.label)+' · günstiger Positionsrang P'+fmt(a.percentile):E(a.reason)}</div><p>Datenbasis: ${data.gameBasis?fmt(data.games)+' Einsätze (mindestens 3)':fmt(data.minutes)+' Minuten (mindestens 120)'}. Radarquoten werden ohne Mindestversuche und ohne Glättung verglichen. Kleine Versuchszahlen können extreme Ränge erzeugen; die Tabellen können deshalb anders bewerten.</p>`)};el.onclick=show;el.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();show()}}})}
 async function switchPeriod(select){const id=select.dataset.radarPeriod,info=bases.get(id),section=select.closest('.player-radar'),note=section.querySelector('[data-radar-note]'),value=select.value;note.hidden=true;
  try{let data;if(value==='season')data=makeData(info,model,id);else{const n=+value,rd=await loadRoundFile(n),src=info.position==='G'?rd.keeper:rd.field,row=(src||[]).find(r=>r.player===info.player&&r.team===info.team)||(rd.field||[]).find(r=>r.player===info.player&&r.team===info.team);
   if(!row||!(row.stats?.games>0)){note.textContent='In diesem Spiel ohne Einsatz – kein Spieltags-Radar.';note.hidden=false;return}
   const label=select.selectedOptions[0].textContent;data={...makeData({...info,stats:row.stats,round:n},roundModel(n,rd),id),round:n,season:label.split(' (')[0].replace(' · ',' · ')+' · 2026/27'};
   const min=info.position==='G'?POLICY.minKeeperRoundMinutes:POLICY.minRoundMinutes;note.textContent=`Spieltags-Radar: Werte nur aus diesem Spiel, verglichen mit allen Spielern derselben Position an diesem Spieltag (mindestens ${min} Minuten Einsatz). Gleiche Farbstufen wie beim Saison-Radar.`;note.hidden=false}
   registry.set(id,data);section.querySelector('.radar-graphic').innerHTML=radarSVG({...data,compact:true});const vt=section.querySelector('.radar-values');if(vt)vt.innerHTML='<summary>Alle Radarwerte &amp; Datenbasis</summary>'+valueTable(data);bindAxes(section)}
  catch(e){note.textContent='Spieltagsdaten konnten nicht geladen werden.';note.hidden=false}}
 function bind(root){bindAxes(root);root.querySelectorAll('[data-radar-open]').forEach(el=>el.onclick=()=>open(el.dataset.radarOpen));root.querySelectorAll('[data-radar-period]').forEach(el=>el.onchange=()=>switchPeriod(el))}return {render,bind};
}
