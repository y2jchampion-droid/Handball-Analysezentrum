import {registerHistoryCompare,historicalLineup} from './history-compare.mjs';
import {playerShots} from './player-shots.mjs';
import {archiveSeasons} from './profile-seasons.mjs?v=archive2018';
import {createPlayerRadar} from './player-radar.mjs?v=archive-minutes';
import {normalizePosition} from './benchmarks.mjs';
import {historyStandings} from './history-standings.mjs';
import {historicMatchDetails} from './history-match.mjs';

const seasons = ['2026/27','2025/26','2024/25','2023/24','2022/23','2021/22','2020/21','2019/20','2018/19'];
const pending = new Map();
const number = new Intl.NumberFormat('de-DE',{maximumFractionDigits:2});
const date = new Intl.DateTimeFormat('de-DE',{dateStyle:'medium',timeZone:'Europe/Berlin'});
const esc = value => String(value ?? '').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const metrics = {
  field:[['goalsScored','Tore'],['assists','Assists'],['shots','Würfe'],['shootingAccuracy','Wurfquote','%'],['sevenMetreGoalsScored','7-m-Tore'],['technicalFaults','Technische Fehler'],['avg','Ø HPI','fixed'],['crunchAvg','Ø Crunchtime','fixed']],
  keeper:[['goalKeeperShotsSaved','Paraden'],['goalKeeperSaveAccuracy','Fangquote','%'],['goalKeeperSevenMetreShotsSaved','7-m-Paraden'],['goalKeeperSevenMetreSaveAccuracy','7-m-Fangquote','%'],['goalsScored','Tore'],['avg','Ø HPI','fixed'],['crunchAvg','Ø Crunchtime','fixed']],
  team:[['goalsScored','Tore'],['goalKeeperGoalsAgainst','Gegentore'],['shootingAccuracy','Wurfquote','%'],['goalKeeperSaveAccuracy','Fangquote','%'],['fastBreakGoalsScored','Gegenstoßtore'],['technicalFaults','Technische Fehler']]
};
let current;
export function setHistoryCurrent(data) {current=data;}

function load(season) {
  if(season===seasons[0]) {
    const names=new Map(current.players.map(p=>[p.id,p.name]));
    const teams=new Map(current.teams.map(t=>[t.id,t.name]));
    const rows=key=>current[key].map(r=>({...r.stats,team_id:r.team,team:teams.get(r.team),spieler_id:r.player,spieler:names.get(r.player)}));
    return Promise.resolve({
      field:rows('field'),keeper:rows('keeper'),team:rows('team'),roster:current.roster,
      hpi:current.hpi.map(p=>({spieler_id:p.dc_id,team_id:p.team?.dc_id,position:p.position,spieler:names.get(p.dc_id),matchdays:p.index?.matchdays,avg:p.index?.avg})),
      crunch:(current.crunch||[]).map(p=>({spieler_id:p.dc_id,team_id:p.team?.dc_id,avg:p.crunchtime?.avg})),
      matches:current.matches.filter(m=>m.status==='CONFIRMED').map(m=>({spieltag:m.spieltag,datum_utc:m.anwurf_utc,heim_id:m.homeId,gast_id:m.awayId,heim:teams.get(m.homeId),gast:teams.get(m.awayId),heimtore:m.heimtore,gasttore:m.auswaertstore,zuschauer:m.zuschauer}))
    });
  }
  if(!pending.has(season)) pending.set(season,fetch('/data/history/'+season.replace('/','-')+'.json?v=season-photos').then(r=>{
    if(!r.ok)throw Error('Saison fehlt');
    return r.json();
  }).catch(error=>{pending.delete(season);throw error;}));
  return pending.get(season);
}

export function value(row,key,unit,basis) {
  const raw=row[key];
  if(!Number.isFinite(raw))return null;
  if(unit||basis==='total')return raw;
  if(basis==='game')return row.games>0?raw/row.games:null;
  const minutes=playingMinutes(row);
  return minutes>0?60*raw/minutes:null;
}
function playingMinutes(row) {
  const match=typeof row.timeOnPlayingField==='string' && row.timeOnPlayingField.match(/^PT(?:(\d+(?:\.\d+)?)H)?(?:(\d+(?:\.\d+)?)M)?(?:(\d+(?:\.\d+)?)S)?$/);
  const hours=match?(Number(match[1]||0)+Number(match[2]||0)/60+Number(match[3]||0)/3600):0;
  return hours>0?hours*60:null;
}
const format=(n,unit)=>Number.isFinite(n)?number.format(n)+(unit==='%'?' %':''):'–';
const cell=(row,[key,,unit],basis)=>format(value(row,key,unit,basis),unit);
const table=(headers,rows)=>`<div class="card table-scroll"><table><thead><tr>${headers.map(h=>`<th scope="col">${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.map(row=>`<tr>${row.map(c=>`<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
const option=(v,l,selected)=>`<option value="${esc(v)}" ${v===selected?'selected':''}>${esc(l)}</option>`;
const control=(name,label,items,selected)=>`<label>${label}<select data-history="${name}">${items.map(([v,l])=>option(v,l,selected)).join('')}</select></label>`;
const profileURL=(kind,id,season)=>'#'+(kind==='team'?'team':'player')+'/'+encodeURIComponent(id)+'?season='+encodeURIComponent(season);

function stats(data,kind) {
  const key=r=>r.spieler_id+'|'+r.team_id;
  const hpi=new Map((data.hpi||[]).map(r=>[key(r),r.avg]));
  const crunch=new Map((data.crunch||[]).map(r=>[key(r),r.avg]));
  const rows=data[kind]||[];
  const keepers=new Set(data.keeper.filter(r=>normalizePosition(r.position)==='G'||r.goalKeeperShotsSaved>0||r.goalKeeperGoalsAgainst>0).map(key));
  if(kind==='team')return rows;
  return rows.filter(r=>r.games>0 && (kind==='keeper'?keepers.has(key(r)):!keepers.has(key(r))))
    .map(r=>({...r,avg:hpi.get(key(r)),crunchAvg:crunch.get(key(r))}));
}

function comparisonMetrics(kind,datasets) {
  const defaults=metrics[kind]||[];
      const available=new Set(datasets.flatMap(d=>(d[kind]||[]).flatMap(r=>Object.keys(r).filter(key=>Number.isFinite(r[key])))));
      const extra=(current.metrics||[]).filter(m=>available.has(m.id)&&!defaults?.some(([key])=>key===m.id)&&!['games','timePlayedPerMatch'].includes(m.id))
        .map(m=>[m.id,m.label||m.name||m.id,/Accuracy$/.test(m.id)?'%':/speedMax|PerGoalsAgainst|handballPerformanceIndex/.test(m.id)?'fixed':undefined]);
  return [...defaults,...extra];
}
registerHistoryCompare({seasons,load,stats,value,metricsFor:comparisonMetrics});

function matchRows(data) {
  return table(['Spieltag','Datum','Heim','Gast','Ergebnis','Zuschauer'],[...data.matches].sort((a,b)=>String(b.datum_utc).localeCompare(String(a.datum_utc))).map(r=>[esc(r.spieltag),r.datum_utc?date.format(new Date(/(?:Z|[+-]\d\d:\d\d)$/.test(r.datum_utc)?r.datum_utc:r.datum_utc+'Z')):'–',esc(r.heim),esc(r.gast),r.spiel_id?historicMatchDetails(r):r.heimtore+':'+r.gasttore,format(r.zuschauer)]));
}

const rankPositions={RB:'Rückraum rechts',LB:'Rückraum links',CB:'Rückraum Mitte',P:'Kreis',LW:'Linksaußen',RW:'Rechtsaußen',G:'Torwart'};
function positionRanks(view,datasets) {
  const pos=view.rankPosition||'RB', kind=pos==='G'?'keeper':'field';
  const list=metrics[kind].filter(([k])=>k!=='goalKeeperSevenMetreSaveAccuracy'), metric=list.find(m=>m[0]===view.rankMetric)||list[0];
  const [key,,unit]=metric,basis=view.rankBasis||'game',ascending=key==='technicalFaults';
  const results=[];
  datasets.forEach((data,i)=>{
    const season=seasons[i], roster=new Map(data.roster.map(r=>[r.team+'|'+r.player,normalizePosition(r.position)]));
    const cohort=[];
    for(const r of stats(data,kind)){
      const position=normalizePosition(r.position)||roster.get(r.team_id+'|'+r.spieler_id);
      if(position!==pos||r.games<3)continue;
      const minutes=playingMinutes(r);
      if(!unit&&basis==='hour'&&(!['2025/26','2026/27'].includes(season)||minutes<120))continue;
      const attempts=key==='shootingAccuracy'?r.shots:key==='goalKeeperSaveAccuracy'&&Number.isFinite(r.goalKeeperShotsSaved)&&Number.isFinite(r.goalKeeperGoalsAgainst)?r.goalKeeperShotsSaved+r.goalKeeperGoalsAgainst:null;
      if(unit==='%'&&!(attempts>=10))continue;
      const performance=value(r,key,unit,basis);
      if(performance!==null)cohort.push({r,performance,minutes,attempts});
    }
    cohort.sort((a,b)=>(ascending?1:-1)*(a.performance-b.performance));
    const mean=cohort.reduce((sum,x)=>sum+x.performance,0)/cohort.length;
    let rank=0;
    cohort.forEach(({r,performance,minutes,attempts},j)=>{
      if(j===0||performance!==cohort[j-1].performance)rank=j+1;
      if(view.query&&!(r.spieler+' '+r.team).toLocaleLowerCase('de').includes(view.query.toLocaleLowerCase('de')))return;
      results.push([season,'<a href="'+profileURL('player',r.spieler_id,season)+'&amp;team='+encodeURIComponent(r.team_id)+'">'+esc(r.spieler)+'</a>',esc(r.team),rank+' / '+cohort.length,format(performance,unit),format(mean,unit),format(performance-mean)+(unit==='%'?' PP':''),r.games,format(minutes),...(unit==='%'?[format(attempts)]:[])]);
    });
  });
  const controls=control('rankPosition','Position',Object.entries(rankPositions),pos)+control('rankMetric','Kennzahl',list.map(([k,l])=>[k,l]),key)+(!unit?control('rankBasis','Bezugsbasis',[['game','Pro Spiel'],['total','Saison gesamt'],['hour','Pro 60 Minuten']],basis):'');
  const page=view.rankPage||0;
  return '<div class="filters">'+controls+'<form><label>Spieler oder Verein <input name="query" type="search" value="'+esc(view.query)+'"></label><button class="btn light">Suchen</button></form></div><p>Rang innerhalb derselben Position und Saison · mindestens drei Einsätze. Quoten ab zehn Versuchen, Pro-60-Werte ab 120 Minuten in Spielzeiten mit verlässlicher Zeitbasis. Das Positionsmittel ist der Durchschnitt der qualifizierten Spielerwerte.</p>'+
    (results.length?table(['Saison','Spieler','Verein','Positionsrang','Wert','Positionsmittel','Abstand','Einsätze','Minuten',...(unit==='%'?['Versuche']:[])],results.slice(page*50,page*50+50)):'<p>Keine passenden Saisonwerte.</p>')+
    (page?'<button class="btn light" data-rank-page="-1">Zurück</button>':'')+((page+1)*50<results.length?'<button class="btn light" data-rank-page="1">Weitere Platzierungen</button>':'');
}

function rosterChanges(view,current,previous,season) {
  const clubs=current.team.filter(t=>previous.team.some(p=>p.team_id===t.team_id)).sort((a,b)=>a.team.localeCompare(b.team,'de'));
  const team=clubs.find(t=>t.team_id===view.moveClub)||clubs[0];
  if(!team)return '<p>Kein gemeinsamer Verein in diesen beiden HBL-Spielzeiten.</p>';
  const totals=(d,id)=>d.team.find(t=>t.team_id===id)||{};
  const club=team.team_id, currentRoster=current.roster.filter(p=>p.team===club), previousRoster=previous.roster.filter(p=>p.team===club);
  const previousIds=new Set(previousRoster.map(p=>p.player)),currentIds=new Set(currentRoster.map(p=>p.player));
  const metrics=[['goalsScored','Tore'],['shots','Würfe'],['assists','Assists'],['sevenMetreGoalsScored','7-m-Tore']];
  const tables=[['Neu im Saisonkader',current,currentRoster.filter(p=>!previousIds.has(p.player)),season],['Nur im Vorjahreskader',previous,previousRoster.filter(p=>!currentIds.has(p.player)),seasons[seasons.indexOf(season)+1]]];
  const describe=(v,t)=>Number.isFinite(v)?format(v)+(t>0?' ('+format(100*v/t,'%')+')':''):'–';
  return control('moveClub','Verein',clubs.map(t=>[t.team_id,t.team]),club)+'<p>Kadervergleich mit der Vorsaison. Jede Zahl zeigt den Saisonwert und seinen Anteil am Mannschaftswert bis zum jeweiligen Datenstand.</p>'+tables.map(([title,data,players,year])=>{
    const rows=data.field.filter(r=>r.team_id===club), total=totals(data,club);
    return '<h3>'+title+' · '+esc(year)+'</h3>'+table(['Spieler',...metrics.map(m=>m[1])],players.map(p=>{
      const r=rows.find(r=>r.spieler_id===p.player)||data.keeper.find(r=>r.team_id===club&&r.spieler_id===p.player)||{};
      return ['<a href="'+profileURL('player',p.player,year)+'&amp;team='+encodeURIComponent(club)+'">'+esc(r.spieler||p.name||p.player)+'</a>',...metrics.map(([k])=>describe(r[k],total[k]))];
    }));
  }).join('');
}

class SeasonHistory extends HTMLElement {
  connectedCallback() {
    const p=new URLSearchParams(location.hash.split('?')[1]);
    this.embedded=this.hasAttribute('entity');
    this.kind=this.getAttribute('kind') || (['field','keeper','team','matches','standings','compare','lineup','ranks','moves'].includes(p.get('kind'))?p.get('kind'):'field');
    this.entity=this.getAttribute('entity') || p.get('id') || '';
    this.season=seasons.includes(p.get('season'))?p.get('season'):seasons[1];
    this.basis='game';
    this.sort='';
    this.query='';
    this.onchange=event=>{
      const name=event.target.dataset.history;
      if(!name)return;
      this[name]=event.target.value;this.rankPage=0;
      if(name==='kind'){this.entity='';this.query='';this.sort='';if(this.kind==='team'&&this.basis==='hour')this.basis='game';}
      this.draw();
    };
    this.onsubmit=event=>{event.preventDefault();this.rankPage=0;this.query=new FormData(event.target).get('query').trim();this.draw();};
    this.onclick=event=>{
      const page=event.target.closest('[data-rank-page]');if(page){this.rankPage=(this.rankPage||0)+Number(page.dataset.rankPage);this.draw();return;}
      if(event.target.closest('[data-history-reset]')){this.entity='';this.draw();}
    };
    const disclosure=this.closest('details');
    if(disclosure&&!disclosure.open) {
      disclosure.addEventListener('toggle',()=>{if(disclosure.open&&!this.request)this.draw();});
    } else this.draw();
  }
  async draw() {
    const request=this.request=(this.request||0)+1;
    if(!this.innerHTML)this.textContent='Saisondaten werden geladen …';
    try {
      const comparison=Boolean(this.entity);
      const selections=comparison||this.kind==='ranks'?seasons:this.kind==='moves'?seasons.slice(seasons.indexOf(this.season),seasons.indexOf(this.season)+2):[this.season];
      const datasets=await Promise.all(selections.map(load));
      if(request!==this.request||!this.isConnected)return;
      const kind=this.kind, defaults=metrics[kind], basis=this.basis;
      const extra=defaults?comparisonMetrics(kind,datasets).slice(defaults.length):[];
      const cols=defaults&&[...defaults,...extra.filter(([key])=>key===this.sort)];
      const basisControl=cols?control('basis','Bezugsbasis',[['game','Pro Spiel'],['total','Saison gesamt'],...(kind==='team'?[]:[['hour','Pro 60 Minuten']])],basis):'';
      const filters=this.embedded?'':control('kind','Ansicht',[['field','Feldspieler'],['keeper','Torhüter'],['team','Teams'],['standings','Tabelle'],['matches','Ergebnisse'],['lineup','HPI-Mannschaft der Saison'],['compare','Direktvergleich'],['ranks','Positionsranglisten seit 2018/19'],['moves','Kaderwechsel']],kind);
      let content;
      if(kind==='moves')content=datasets[1]?rosterChanges(this,...datasets,this.season):'<p>Für diese Saison fehlt der Vorjahreskader im Archiv.</p>';
      else if(kind==='ranks')content=positionRanks(this,datasets);
      else if(kind==='compare')content='<history-compare season="'+esc(this.season)+'"></history-compare>';
      else if(kind==='lineup')content=historicalLineup(datasets[0],this.season);
      else if(kind==='standings')content=historyStandings(datasets[0],this.season,this);
      else if(!cols)content=matchRows(datasets[0]);
      else {
        const name=r=>kind==='team'?r.team:r.spieler;
        const entity=r=>kind==='team'?r.team_id:r.spieler_id;
        const query=this.query.toLocaleLowerCase('de');
        const rows=datasets.flatMap((d,i)=>stats(d,kind).filter(r=>comparison?entity(r)===this.entity:!query||[name(r),r.team].some(v=>v?.toLocaleLowerCase('de').includes(query))).map(r=>({...r,season:selections[i]})));
        const sort=cols.find(([key])=>key===this.sort)||cols[0];
        if(!comparison)rows.sort((a,b)=>(value(b,sort[0],sort[2],basis)??-Infinity)-(value(a,sort[0],sort[2],basis)??-Infinity)||String(name(a)).localeCompare(String(name(b)),'de'));
        const headings=['Saison',kind==='team'?'Verein':'Spieler',...(kind==='team'?[]:['Verein']),'Spiele',...(kind==='team'?[]:['Minuten']),...cols.map(([,l])=>l)];
        const seasonLabel=s=>s===seasons[0]?s+' · laufend':s;
        content=rows.length?table(headings,rows.map(r=>[seasonLabel(r.season),comparison?esc(name(r)):`<a href="${profileURL(kind,entity(r),r.season)}">${esc(name(r))}</a>`,...(kind==='team'?[]:[esc(r.team)]),format(r.games),...(kind==='team'?[]:[format(playingMinutes(r))]),...cols.map(c=>cell(r,c,basis))])):'<p>Für diese Auswahl liegen keine Saisonwerte vor.</p>';
      }
      const seasonControl=comparison||kind==='compare'||kind==='ranks'?'':control('season','Saison',seasons.map(s=>[s,s===seasons[0]?s+' · laufend':s]),this.season);
      const queryControl=cols&&!comparison?`<form><label>Spieler oder Verein <input type="search" name="query" value="${esc(this.query)}"></label><button class="btn light">Suchen</button></form>`:'';
      const sortControl=cols?control('sort',comparison?'Zusätzliche Kennzahl':'Sortieren nach',comparison?[['','Standard'],...extra.map(([k,l])=>[k,l])]:[...defaults,...extra].map(([k,l])=>[k,l]),this.sort||(comparison?'':cols[0][0])):'';
      this.innerHTML=`<section class="profile-section"><h2>${comparison?'Saisonverlauf':'HBL-Saisonarchiv'}</h2><div class="filters">${filters}${seasonControl}${basisControl}${sortControl}${queryControl}${comparison&&!this.embedded?'<button type="button" class="btn light" data-history-reset>Zur Saisonübersicht</button>':''}</div>${content}<p class="sub">${cols?'Quoten, HPI und Crunchtime stehen in ihrer Originaleinheit. Striche kennzeichnen fehlende Werte oder fehlende Bezugsgrößen.':''}</p>${!comparison&&kind!=='compare'&&kind!=='ranks'&&this.season!==seasons[0]?'<a download href="/data/history/'+this.season.replace('/','-')+'.json">Saisondaten als JSON laden</a>':''}</section>`;
    } catch {
      if(request===this.request)this.textContent='Die Saisondaten konnten nicht geladen werden.';
    }
  }
}
customElements.define('season-history',SeasonHistory);

export function profileSeason(){
  const season=new URLSearchParams(location.hash.split('?')[1]).get('season');
  return seasons.includes(season)?season:seasons[0];
}
export function seasonSelector(player){
  const available=seasons.filter((season,i)=>!player||season===profileSeason()||(i===0?current.roster.some(r=>r.player===player):Boolean(archiveSeasons[player] & (1<<i))));

  const [path,query]=location.hash.split('?');
  const links=available.map(season=>{
    const params=new URLSearchParams(query);
    params.set('season',season);
    return `<a href="${esc(path+'?'+params)}"${season===profileSeason()?' aria-current="true"':''}>${esc(season)}</a>`;
  }).join('');
  return `<details class="profile-season-picker"><summary>Saison <strong>${esc(profileSeason())}</strong></summary><nav aria-label="Saison auswählen">${links}</nav></details>`;
}
const axisKeys={
  field:['goalsScored','assists','shootingAccuracy','fastBreakGoalsScored','steals','blocks'],
  keeper:['goalKeeperShotsSaved','goalKeeperSaveAccuracy','goalKeeperWingSaveAccuracy','goalKeeperPivotSaveAccuracy','goalKeeperNineMetreSaveAccuracy','goalKeeperFastBreakSaveAccuracy'],
  team:['goalsScored','shootingAccuracy','fastBreakGoalsScored','goalKeeperSaveAccuracy','steals','blocks']
};
const labels={goalsScored:'Tore',assists:'Assists',shootingAccuracy:'Wurfquote',fastBreakGoalsScored:'Gegenstoßtore',steals:'Ballgewinne',blocks:'Blocks',goalKeeperShotsSaved:'Paraden',goalKeeperSaveAccuracy:'Fangquote',goalKeeperWingSaveAccuracy:'Fangquote Außen',goalKeeperPivotSaveAccuracy:'Fangquote Kreis',goalKeeperNineMetreSaveAccuracy:'Fangquote 9 m',goalKeeperFastBreakSaveAccuracy:'Fangquote Gegenstoß'};
function seasonRadar(row,peers,kind){
  const axes=axisKeys[kind].map(key=>{
    const unit=key.endsWith('Accuracy')?'%':null;
    const raw=value(row,key,unit,'game');
    const cohort=peers.map(r=>value(r,key,unit,'game')).filter(Number.isFinite);
    const rank=raw===null||!cohort.length?null:100*cohort.reduce((n,v)=>n+(v<raw?1:v===raw?.5:0),0)/cohort.length;
    return {key,raw,unit,rank};
  });
  const point=(i,r)=>[120+85*r*Math.sin(i*Math.PI/3),120-85*r*Math.cos(i*Math.PI/3)].join(',');
  const ring=r=>axes.map((_,i)=>point(i,r)).join(' ');
  const shape=axes.every(a=>a.rank!==null)?'<polygon points="'+axes.map((a,i)=>point(i,a.rank/100)).join(' ')+'" fill="currentColor" fill-opacity=".2" stroke="currentColor"/>':'';
  const svg='<svg viewBox="0 0 240 240" width="240" style="max-width:100%" role="img" aria-label="Saisonradar, Achsenwerte in der Tabelle">'+[.25,.5,.75,1].map(r=>'<polygon points="'+ring(r)+'" fill="none" stroke="currentColor" opacity=".25"/>').join('')+axes.map((a,i)=>{const [x,y]=point(i,1).split(',');const [tx,ty]=point(i,1.18).split(',');return '<line x1="120" y1="120" x2="'+x+'" y2="'+y+'" stroke="currentColor" opacity=".3"/><text x="'+tx+'" y="'+ty+'" text-anchor="middle" dominant-baseline="central" fill="currentColor">'+(i+1)+'</text>';}).join('')+shape+axes.map((a,i)=>{if(a.rank===null)return '';const [x,y]=point(i,a.rank/100).split(',');return '<circle cx="'+x+'" cy="'+y+'" r="3" fill="currentColor"/>';}).join('')+'</svg>';
  return '<h3>Saisonradar</h3>'+svg+table(['Achse','Kennzahl','Wert','Perzentil'],axes.map((a,i)=>[i+1,labels[a.key]+(a.unit?'':' pro Spiel'),format(a.raw,a.unit),format(a.rank)]))+'<p class="sub">Vergleich mit '+({field:'Feldspielern',keeper:'Torhütern',team:'Teams'})[kind]+' derselben HBL-Saison. Höhere Perzentile liegen weiter außen. Bei Vereinswechsel zählt jede Station einzeln.</p>';
}
let historyRadar;
export function bindHistoricRadar(root){historyRadar?.bind(root);}
function historicalPositions(data,toast){
  const key=r=>r.team_id+'|'+r.spieler_id;
  const positions=new Map(data.hpi.map(r=>[key(r),normalizePosition(r.position)]));
  const rows=kind=>data[kind].map(r=>({player:r.spieler_id,team:r.team_id,stats:r,position:normalizePosition(r.position)||positions.get(key(r))}));
  const field=rows('field'),keeper=rows('keeper');
  const indices=(list,metric)=>(list||[]).map(r=>({dc_id:r.spieler_id,team:{dc_id:r.team_id},[metric]:{avg:r.avg}}));
  historyRadar=createPlayerRadar({D:{meta:{hasMinutes:profileSeason()==='2025/26'},field,keeper,roster:field,hpi:indices(data.hpi,'index'),crunch:indices(data.crunch,'crunchtime')},toast});
  const season=profileSeason();
  const hannover='fea93a14-3952-11ef-a7e0-af5c55c3771d';
  const shortAppearances=new Set([
    '1c0eea45-3956-11ef-9547-1fafd93a56d6', // Sindre Aho
    'f39065ff-3954-11ef-949e-4143a9146400', // Maxim Orlov
  ]);
  return r=>{
    if(season==='2025/26' && r.team_id===hannover && shortAppearances.has(r.spieler_id)) return '';
    const position=normalizePosition(r.position)||positions.get(key(r));
    const names={RB:'Rückraum rechts',LB:'Rückraum links',CB:'Rückraum Mitte',G:'Torwart',P:'Kreis',RW:'Rechtsaußen',LW:'Linksaußen'};
    return historyRadar.render({showShortAppearance:profileSeason()==='2025/26',season:profileSeason(),name:r.spieler,teamName:r.team,player:r.spieler_id,team:r.team_id,position,positionLabel:names[position]||'Position unbekannt',stats:r});
  };
}
function seasonPortrait(row, season, large=false) {
  if(!row?.image || !row?.imageSource) return '';
  const label=[row.name, season].filter(Boolean).join(' · ');
  const image='<img class="player-portrait'+(large?' player-portrait-large':'')+'" '+(large?'':'loading="lazy" width="40" height="40" ')+'alt="'+esc(label)+'" src="'+esc(row.image)+'">';
  return large?'<a href="'+esc(row.imageSource)+'" target="_blank" rel="noopener noreferrer" title="'+esc('Bildquelle · '+label)+'" aria-label="'+esc('Bildquelle · '+label)+'">'+image+'</a>':image;
}
function historicalRoster(data,id,season){
  const players=data.roster.filter(r=>r.team===id).sort((a,b)=>(Number(a.bib)||999)-(Number(b.bib)||999)||String(a.name).localeCompare(String(b.name),'de'));
  const positions={G:'Tor',LW:'Linksaußen',LB:'Rückraum links',CB:'Rückraum Mitte',RB:'Rückraum rechts',RW:'Rechtsaußen',P:'Kreis'};
  return '<section class="profile-section"><h2>Kader '+esc(season)+'</h2><p class="sub">'+players.filter(r=>r.imageSource&&r.image).length+' von '+players.length+' Kadereinträgen mit belegtem Saisonfoto.</p>'+table(['Nr.','Spieler','Position'],players.map(r=>{
    const name=esc(r.name||'Name nicht überliefert');
    const image=seasonPortrait(r,season);
    return [esc(r.bib||'–'),'<a class="roster-person" href="'+profileURL('field',r.player,season)+'&amp;team='+encodeURIComponent(id)+'">'+image+name+'</a>',esc(positions[normalizePosition(r.position)]||'–')];
  }))+'</section>';
}
export async function seasonProfile(section,id,assets={}){
  const season=profileSeason(),data=await load(season);
  const team=section==='teamprofile';
  const kind=team?'team':stats(data,'keeper').some(r=>r.spieler_id===id)?'keeper':'field';
  const peers=stats(data,kind),rows=peers.filter(r=>(team?r.team_id:r.spieler_id)===id);
  const name=(rows[0]||{})[team?'team':'spieler']||(!team&&data.roster?.find(r=>r.player===id)?.name)||current[team?'teams':'players'].find(r=>r.id===id)?.name||'Saisonprofil';
  let wrapper='';
  let heading='<h1>'+esc(name)+'</h1><p>HBL · Saison '+esc(season)+'</p>';
  if(!team){
    const clubs=[...new Set(rows.map(r=>r.team))];
    const stations=(data.roster||[]).filter(r=>r.player===id);
    const selectedTeam=new URLSearchParams(location.hash.split('?')[1]).get('team');
    const station=stations.find(r=>r.team===selectedTeam)||(stations.length===1?stations[0]:null);
    const photo=seasonPortrait(station,season,true);
    const metric=kind==='keeper'?'goalKeeperShotsSaved':'goalsScored';
    wrapper='<article class="player-page club-profile" style="'+(assets.clubStyle?.(clubs[0])||'')+'">';
    heading='<div class="player-page-nav"><a class="back-link" href="#history?season='+encodeURIComponent(season)+'">← Zum Saisonarchiv</a></div><header class="player-header entity-header entity-header-player workspace-profile">' + (photo?'<div class="profile-photo entity-portrait">'+photo+'</div>':'') + '<div class="player-heading entity-identity"><p class="player-club entity-kicker">'+(rows.length===1?(assets.teamCrest?.(rows[0].team_id)||''):'')+esc(clubs.join(' · '))+'</p><h1 id="player-page-title" tabindex="-1">'+esc(name)+'</h1></div>'+seasonSelector(id)+rows.map(r=>'<div class="entity-key"><span>'+(kind==='keeper'?'Paraden':'Tore')+'</span><strong>'+format(r[metric])+'</strong><small>'+esc(season)+' · '+format(r.games)+' Einsätze'+(rows.length>1?' · '+esc(r.team):'')+'</small></div>').join('')+'</header>';
  }
  if(!rows.length)return wrapper+heading+'<p>Für diese Saison liegen keine Einsatzdaten vor.</p>'+(wrapper?'</article>':'');
  if(team)heading+=historicalRoster(data,id,season);
  const draw=team?r=>seasonRadar(r,peers,kind):historicalPositions(data,assets.toast);
  const comparison='<details class="quiet-details"><summary>Saisons vergleichen</summary><season-history kind="'+kind+'" entity="'+esc(id)+'"></season-history></details>';

  const official=team&&data.standings?.find(r=>r.id===id);
  const coverageNote=official&&official.played!==rows[0].games?'<p class="notice">Die HBL-Teamstatistik umfasst '+format(rows[0].games)+' von '+format(official.played)+' Ligaspielen.</p>':'';
  return wrapper+heading+coverageNote+rows.map(r=>'<section class="profile-section">'+(rows.length>1&&!team?seasonPortrait(data.roster.find(p=>p.player===id&&p.team===r.team_id),season,true):'')+(team||rows.length>1?'<h2>'+esc(r.team)+'</h2><p>'+format(r.games)+' Spiele</p>':'')+draw(r)+(kind==='field'?playerShots(null,r.spieler_id,r.team_id,r):'')+table(['Saisonstatistik','Wert'],Object.entries(r).filter(([k,v])=>Number.isFinite(v)).map(([k,v])=>[esc(metrics[kind].find(m=>m[0]===k)?.[1]||labels[k]||current.metrics?.find(m=>m.id===k)?.label||k),format(v,/Accuracy$/.test(k)?'%':null)]))+'</section>').join('')+(team?matchRows({...data,matches:data.matches.filter(m=>m.heim_id===id||m.gast_id===id)},false):'')+comparison+(wrapper?'</article>':'');
}

class CurrentSeasonRadar extends HTMLElement {
  async connectedCallback(){
    const data=await load(seasons[0]);
    const id=this.getAttribute('entity');
    const kind=this.getAttribute('kind')==='team'?'team':stats(data,'keeper').some(r=>r.spieler_id===id)?'keeper':'field';
    const peers=stats(data,kind);
    const rows=peers.filter(r=>(kind==='team'?r.team_id:r.spieler_id)===id);
    this.innerHTML=rows.length?rows.map(r=>'<section><h3>'+esc(r.team)+'</h3>'+seasonRadar(r,peers,kind)+'</section>').join(''):'<p>Keine Einsatzdaten für diese Saison.</p>';
  }
}
customElements.define('current-season-radar',CurrentSeasonRadar);
