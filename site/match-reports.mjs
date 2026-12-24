import {matchTeamScores, scoreParts, teamScoreMethod} from './match-team-score.mjs?v=hbl-115';
import {viewSwitch,bindViewSwitch} from './analysis-views.mjs';
// Match detail is fetched per game so the season menu stays small.
const base = 'data/match-reports/';
const sample = 'sr:sport_event:72473280';
const number = new Intl.NumberFormat('de-DE', { maximumFractionDigits: 2 });
const dateLabel = new Intl.DateTimeFormat('de-DE', { timeZone: 'Europe/Berlin', day: '2-digit', month: '2-digit', year: 'numeric' });
const timeLabel = new Intl.DateTimeFormat('de-DE', { timeZone: 'Europe/Berlin', hour: '2-digit', minute: '2-digit' });
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const person = p => p?.name?.split(', ').reverse().join(' ') || '';
const score = e => e.home_score + ':' + e.away_score;
const signed = n => n > 0 ? '+' + n : String(n);
const statistic = {
  goals_scored:'Tore', shots:'Würfe', shot_accuracy:'Wurfquote', field_goals:'Feldtore',
  seven_m_goals:'Siebenmetertore', assists:'Vorlagen', steals:'Ballgewinne', blocks:'Blocks',
  shots_on_goal:'Würfe aufs Tor', shots_off_goal:'Würfe am Tor vorbei', shots_against:'Würfe gegen',
  saves:'Paraden', save_accuracy:'Paradenquote', goals_conceded:'Gegentore', seven_m_saves:'Gehaltene Siebenmeter',
  goalkeeper_minutes_played:'Torwart-Spielzeit', technical_fouls:'Technische Fehler',
  suspensions:'Zeitstrafen', yellow_cards:'Gelbe Karten', red_cards:'Rote Karten'
};
const types = {
  match_started:'Anpfiff', period_start:'Beginn Spielhälfte', score_change:'Tor', technical_ball_fault:'Technischer Ballfehler',
  technical_rule_fault:'Technischer Regelfehler', shot_saved:'Parade', shot_off_target:'Fehlwurf', shot_blocked:'Block',
  seven_m_awarded:'Siebenmeter herausgeholt', seven_m_missed:'Siebenmeter vergeben', suspension:'Zeitstrafe',
  suspension_over:'Unterzahl abgelaufen', yellow_card:'Gelbe Karte', red_card:'Rote Karte', steal:'Ballgewinn',
  timeout:'Auszeit', timeout_over:'Auszeit beendet', empty_net:'Torwart verlässt das Feld', goalkeeper_back:'Torwart zurück',
  substitution:'Wechsel', period_score:'Halbzeitstand', break_start:'Halbzeitpause', match_ended:'Abpfiff'
};
const tags = {
  penalty:'Siebenmeter', breakthrough:'Durchbruch', pivot:'Kreis', fast_break:'Gegenstoß', direct_free_throw:'Direkter Freiwurf',
  six_meter_left:'6 m links', six_meter_centre:'6 m Mitte', six_meter_right:'6 m rechts',
  nine_meter_left:'9 m links', nine_meter_centre:'9 m Mitte', nine_meter_right:'9 m rechts',
  wing_left:'Linksaußen', wing_right:'Rechtsaußen', back_court:'Eigene Hälfte',
  post:'Pfosten', bar:'Latte', miss:'Vorbei', '1st_half':'1. Halbzeit', '2nd_half':'2. Halbzeit'
};
function statValue(key,value) {
  if (value == null) return '–';
  if (typeof value !== 'number') return esc(value);
  return number.format(value) + (key.endsWith('accuracy') ? ' %' : '');
}
function attribute(e) {
  const parts = [person(e.scorer || e.player)];
  for (const a of e.assists || []) parts.push('Vorlage ' + person(a));
  const roles = { goalkeeper:'Torwart', saved:'Parade', blocked:'Block', substituted_out:'Aus', substituted_in:'Ein' };
  for (const actor of e.players || []) if (roles[actor.type]) parts.push(roles[actor.type] + ' ' + person(actor));
  for (const field of ['method','shot_type','zone','outcome','period_name']) if (tags[e[field]]) parts.push(tags[e[field]]);
  if (e.suspension_minutes) parts.push(e.suspension_minutes + ' min');
  return parts.filter(Boolean).join(' · ');
}
function seconds(e) {
  if (e.match_clock) {
    const [m,s] = e.match_clock.split(':').map(Number);
    return m * 60 + s;
  }
  return Math.max(0, ((e.match_time || 1) - 1) * 60);
}
function clock(e) {
  return e.match_clock || (e.match_time ? e.match_time + '. Min.' : '–');
}

export function scoring(timeline) {
  let half = 1, lastTime = 0;
  const goals = [];
  for (const e of timeline) {
    if (e.type === 'period_start' && e.period_name === '2nd_half') half = 2;
    if (e.type !== 'score_change') continue;
    // If only the minute is available, preserve the feed's event order within it.
    lastTime = Math.max(lastTime, seconds(e));
    goals.push({...e, seconds:lastTime, half, margin:e.home_score - e.away_score});
  }
  return goals;
}

export function hotPhases(goals) {
  const candidates = [];
  for (let start=0; start<goals.length; start++) {
    const side = goals[start].competitor;
    let own = 0, against = 0;
    for (let end=start; end<goals.length; end++) {
      const goal = goals[end];
      if (goal.half !== goals[start].half || goal.seconds - goals[start].seconds > 300) break;
      if (goal.competitor === side) own++; else against++;
      if (goal.competitor === side && own - against >= 3) candidates.push({start,end,side,own,against,net:own-against});
    }
  }
  const phases = [];
  candidates.sort((a,b)=>b.net-a.net || b.own-a.own || a.start-b.start);
  for (const p of candidates) {
    if (!phases.some(q => p.start <= q.end && q.start <= p.end)) phases.push(p);
  }
  return phases.sort((a,b)=>a.start-b.start);
}

const failures=new Set(['technical_rule_fault','technical_ball_fault','shot_saved','shot_blocked','seven_m_missed','shot_off_target']);
function actionText(e,sides){
  return [sides[e.competitor]?.abbreviation, types[e.type]||e.type, attribute(e)].filter(Boolean).join(' · ');
}
export function reportAnalysis(events,goals,phases,sides){
  const positions=new Map(events.map((e,i)=>[e.id,i]));
  const position=g=>positions.get(g.id);
  const before=i=>i?score(goals[i-1]):'0:0';
  const swings=[];
  for(let i=1;i<goals.length;i++){
    const prev=goals[i-1],first=goals[i];
    if(first.half!==prev.half||prev.competitor===first.competitor)continue;
    const lead=prev.margin*(prev.competitor==='home'?1:-1);
    if(lead<1)continue;
    let end=i;
    while(goals[end+1]?.competitor===first.competitor&&goals[end+1].half===first.half&&goals[end+1].seconds-first.seconds<=300)end++;
    if(end-i<2)continue;
    const failed=events.slice(position(prev)+1,position(first)).findLast(e=>e.competitor===prev.competitor&&failures.has(e.type));
    const between=events.slice(position(prev)+1,position(goals[end])+1);
    const evidence=between.filter(e=>e.competitor===prev.competitor&&failures.has(e.type)).slice(0,3);
    const lines=evidence.map(e=>clock(e)+' '+actionText(e,sides));
    swings.push({i,end,text:(failed?'Chance auf +'+(lead+1)+' bei '+score(prev)+'. ':'Bei '+score(prev)+' führt '+sides[prev.competitor].abbreviation+' mit '+lead+'. ')+sides[first.competitor].abbreviation+' erzielt die nächsten '+(end-i+1)+' Tore bis zum '+score(goals[end])+'.',lines});
  }
  // A save can create a chance to extend the lead before the later scoring run starts.
  for(let i=1;i<goals.length;i++){
    const prev=goals[i-1],next=goals[i],side=prev.margin>0?'home':'away';
    if(prev.half!==next.half||Math.abs(prev.margin)<2||next.competitor===side)continue;
    const actions=events.slice(position(prev)+1,position(next));
    const fault=actions.findLast(e=>e.competitor===side&&['technical_ball_fault','technical_rule_fault'].includes(e.type));
    if(!fault)continue;
    const end=goals.findLastIndex(g=>g.half===prev.half&&g.seconds<=next.seconds+300);
    const swing=(prev.margin-goals[end].margin)*(side==='home'?1:-1);
    if(swing<3||swings.some(x=>x.i===i))continue;
    swings.push({i,end:i,text:'Chance auf +'+(Math.abs(prev.margin)+1)+' bei '+score(prev)+'. Nach dem Ballverlust trifft '+sides[next.competitor].abbreviation+' zum '+score(next)+'. Bis '+clock(goals[end])+' schrumpft der Vorsprung um '+swing+' Tore.',lines:[clock(fault)+' '+actionText(fault,sides),clock(next)+' '+actionText(next,sides)]});
  }
  swings.sort((a,b)=>a.i-b.i);
  const runs=phases.map(p=>{
    const first=goals[p.start],last=goals[p.end];
    const from=p.start&&goals[p.start-1].half===first.half?position(goals[p.start-1])+1:position(first);
    const window=events.slice(from,position(last)+1);
    const actions=window.filter(e=>e.competitor!==p.side&&failures.has(e.type));
    const finishes=window.filter(e=>e.competitor===p.side&&e.type==='score_change');
    return 'Von '+before(p.start)+' auf '+score(last)+'. '+(actions.length?'Gestoppte Angriffe: '+actions.map(e=>clock(e)+' '+actionText(e,sides)).join('; ')+'. ':'')+'Treffer: '+finishes.map(e=>[clock(e),person(e.scorer),tags[e.method]||tags[e.shot_type]||tags[e.zone]].filter(Boolean).join(' ')).join('; ')+'.';
  });
  const start=goals.filter(g=>g.seconds<3300).length;
  const close=goals.length>0&&[goals[start-1]?.margin??0,...goals.slice(start).map(g=>g.margin)].some(m=>Math.abs(m)<=2);
  let n=0;
  const closing=[];
  for(const e of events){
    if(e.type==='score_change')n++;
    if(close&&seconds(e)>=3300&&seconds(e)<=3600&&(e.type==='score_change'||failures.has(e.type)||['red_card','suspension','timeout'].includes(e.type)))closing.push({e,n});
  }
  return {swings,runs,closing,start,close};
}

function statsTable(teams) {
  const keys = allStatKeys(teams.map(t=>t.statistics));
  return '<div class="mr-scroll"><table><thead><tr><th>Kennzahl</th>' + teams.map(t=>'<th>'+esc(t.name)+'</th>').join('') +
    '</tr></thead><tbody>' + keys.map(k=>'<tr><th scope="row">'+esc(statistic[k] || k)+'</th>'+teams.map(t=>'<td>'+statValue(k,t.statistics[k])+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
}
function allStatKeys(rows) {
  const found = new Set(rows.flatMap(r=>Object.keys(r || {})));
  return [...new Set([...Object.keys(statistic),...found])].filter(k=>found.has(k));
}
function playersTable(t) {
  const keys=allStatKeys(t.players.map(p=>p.statistics));
  const players=[...t.players].sort((a,b)=>(b.statistics.goals_scored||0)-(a.statistics.goals_scored||0)||person(a).localeCompare(person(b),'de'));
  return '<details><summary>'+esc(t.name)+' · '+players.length+' Spieler</summary><div class="mr-scroll"><table><thead><tr><th>Spieler</th>'+
    keys.map(k=>'<th>'+esc(statistic[k]||k)+'</th>').join('')+'</tr></thead><tbody>'+players.map(p=>'<tr><th scope="row">'+esc(person(p))+'</th>'+keys.map(k=>'<td>'+statValue(k,p.statistics[k])+'</td>').join('')+'</tr>').join('')+'</tbody></table></div></details>';
}
function describeGoal(goals,index,teams) {
  const g=goals[index], prev=goals[index-1]?.margin||0;
  if (!g) return 'Anpfiff · 0:0';
  const team=teams[g.competitor], scorer=person(g.scorer) || 'Torschütze unbekannt';
  const lead=g.margin===0?'Ausgleich':prev===0?'Führung für '+team.name:Math.abs(g.margin)>Math.abs(prev)?'Vorsprung ausgebaut':'Rückstand verkürzt';
  const attrs=attribute({...g,scorer:null,player:null});
  return clock(g)+' · '+score(g)+' · '+scorer+' ('+team.abbreviation+') · '+lead+(attrs?' · '+attrs:'');
}
function chart(goals,phases,teams) {
  const w=640,h=208,l=42,r=624,t=23,b=173;
  const max=Math.max(2,...goals.map(g=>Math.abs(g.margin)));
  const x=s=>l+(r-l)*s/3600, y=v=>(t+b)/2-(b-t)*v/(2*max);
  const steps=['M',l,y(0)];
  for (const g of goals) steps.push('H',x(g.seconds),'V',y(g.margin));
  steps.push('H',r);
  const ticks=[-max,0,max].map(v=>`<line x1="${l}" x2="${r}" y1="${y(v)}" y2="${y(v)}" class="mr-grid"/><text x="33" y="${y(v)+4}" text-anchor="end">${signed(v)}</text>`);
  const times=[0,10,20,30,40,50,60].map(m=>`<text x="${x(m*60)}" y="194" text-anchor="middle">${m}′</text>`);
  const bands=phases.map(p=>`<rect x="${x(goals[p.start].seconds)}" y="${t}" width="${Math.max(2,x(goals[p.end].seconds)-x(goals[p.start].seconds))}" height="${b-t}" class="mr-band mr-${p.side}"/>`);
  return `<svg data-chart viewBox="0 0 ${w} ${h}" aria-label="Torvorsprung im Spielverlauf. Oberhalb von null führt ${esc(teams.home.name)}, unterhalb führt ${esc(teams.away.name)}." role="img">${bands.join('')}${ticks.join('')}${times.join('')}<line x1="${x(1800)}" x2="${x(1800)}" y1="${t}" y2="${b}" class="mr-grid" stroke-dasharray="4 4"/><path d="${steps.join(' ')}" fill="none" stroke="currentColor" stroke-width="2.5" stroke-linejoin="round"/><line data-cross y1="${t}" y2="${b}" stroke="#8c6840" stroke-dasharray="3 3"/><circle data-dot r="6" fill="#8c6840" stroke="white" stroke-width="2"/></svg>`;
}
let indexPromise;
async function getJSON(url) {
  const response=await fetch(url);
  if(!response.ok) throw Error('Spielbericht konnte nicht geladen werden.');
  return response.json();
}
const css = `.mr-ga-filters{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}.mr-ga-filters label{display:flex;flex-direction:column;font-size:11px;gap:3px;flex:1 1 140px}.mr-ga-filters select{min-height:40px;font:inherit;font-size:15px;border-radius:8px;border:1px solid #ccc;background:inherit;color:inherit;padding:0 8px}
.mr-ga td small{display:block;font-size:11px;opacity:.7}.mr-ga td{vertical-align:top}.mr-none{opacity:.5}

.mr-team-scores{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem}
.mr-team-scores>div{padding:.75rem;border-radius:8px;background:#f0f0f0;overflow-wrap:anywhere}
.mr-team-scores strong{display:block;font-size:1.55rem;color:#212121;font-variant-numeric:tabular-nums}
.mr-team-scores small{display:block;margin-top:.25rem}

match-reports{container-type:inline-size;width:100%;overflow-wrap:anywhere}
match-reports .mr label{grid-template-columns:minmax(0,1fr)}
match-reports select,match-reports input{max-width:100%}
match-reports .mr-run-info{grid-column:1/-1;font-size:.88em;line-height:1.55}
match-reports .mr-closing{padding-left:1.4rem}match-reports .mr-closing li{margin:.6rem 0}
@media(max-width:600px){match-reports .mr{width:100%;overflow-x:clip}match-reports select{font-size:16px}match-reports .mr-matchup>*{min-width:0}}

match-reports,.mr{display:block;min-width:0;max-width:100%}.mr{display:grid;grid-template-columns:minmax(0,1fr);gap:1rem;color:inherit}.mr>*,.mr details{min-width:0;max-width:100%}.mr header,.mr output,.mr summary{overflow-wrap:anywhere}.mr *{box-sizing:border-box}.mr label{display:grid;gap:.35rem;font-weight:600}.mr select{width:100%;padding:.65rem;min-width:0;border:1px solid #c2c2c2;border-radius:6px;background:white;color:#1e1e1e;font:inherit}.mr-panel{background:#fff;padding:clamp(12px,2.5vw,24px);border:1px solid #dbdbdb;border-radius:12px;min-width:0}.mr-header{text-align:center}.mr-header h2{font-size:clamp(1.15rem,3vw,1.6rem);margin:.4rem 0}.mr-score{font-size:clamp(2rem,7vw,3.4rem);font-weight:700;line-height:1.2;font-variant-numeric:tabular-nums}.mr-meta,.mr-caption{color:#585858;font-size:.88rem}.mr h3{margin:0 0 .8rem}.mr [data-chart]{width:100%;height:auto;display:block;color:#275d3b;cursor:crosshair;touch-action:pan-y}.mr [data-chart] text{fill:#4a4a4a;font:14px system-ui}.mr-grid{stroke:#b4b4b4;stroke-width:1}.mr-home{fill:#4b9b68}.mr-away{fill:#dc934b}.mr-band{opacity:.20}.mr input[type=range]{width:100%;accent-color:#2f6e46}.mr output{display:block;min-height:2.8em;padding:.7rem .8rem;background:#f0f0f0;border-radius:6px;color:#202020}.mr summary{padding:.8rem .25rem;cursor:pointer;font-weight:650}.mr details+details{border-top:1px solid #dcdcdc}.mr-scroll{width:100%;overflow:auto;overscroll-behavior-inline:contain;max-width:100%;max-height:32rem}.mr table{border-collapse:collapse;width:100%;text-align:left;font-size:.9rem}.mr th,.mr td{padding:.46rem .6rem;border-bottom:1px solid #e0e0e0;white-space:nowrap}.mr th{font-weight:600}.mr thead th{background:#f0f0f0;color:#292929;position:sticky;top:0;z-index:2}.mr tbody th{position:sticky;left:0;background:#fff;z-index:1}.mr td[data-detail]{white-space:normal;min-width:11rem}.mr .mr-btn{display:block;text-align:left;font:inherit;margin:.4rem 0;border:1px solid #d2d2d2;padding:.55rem .7rem;border-radius:6px;background:#fafafa;color:#212121;cursor:pointer;width:100%}.mr .mr-btn[aria-pressed="true"]{border-color:#2f7649;background:#ebebeb}.mr .mr-score-btn{border:0;background:transparent;color:#1a6736;text-decoration:underline;cursor:pointer;font:inherit;padding:0}.mr h4{margin:.8em 0}.mr [data-window]{margin:.5em 0;color:#424242}.mr [data-chart]:focus-visible,.mr button:focus-visible,.mr select:focus-visible{outline:2px solid #336e49;outline-offset:2px}@media(max-width:480px){.mr th,.mr td{padding:.4rem .35rem}.mr td[data-detail]{min-width:8rem}.mr tbody th{max-width:8rem;white-space:normal;overflow-wrap:anywhere}}`;

// Tore & Vorlagen: jede Torszene mit Vorlage (falls erfasst), Position des Passgebers, Zone und xG
const ZN={wing_left:'Außen links',wing_right:'Außen rechts',six_meter_left:'6 m links',six_meter_centre:'6 m Mitte',six_meter_right:'6 m rechts',nine_meter_left:'9 m links',nine_meter_centre:'9 m Mitte',nine_meter_right:'9 m rechts',back_court:'Rückraum über 9 m',unknown:'Zone offen'};
const ST={pivot:'Kreis',fast_break:'Gegenstoß',breakthrough:'Durchbruch',penalty:'Siebenmeter',direct_free_throw:'Direkter Freiwurf'};
const PL={LW:'LA',LB:'RL',CB:'RM',RB:'RR',RW:'RA',P:'KM',G:'TW'};
function xgKind(e){if(e.shot_type==='pivot')return 'pivot';if(e.shot_type==='fast_break')return 'fastBreak';if(e.shot_type==='penalty')return 'sevenMetre';if(e.shot_type)return 'rest';const z=e.zone||'';return z.startsWith('wing')?'wing':z.startsWith('nine')?'nineMetre':z==='back_court'?'backCourt':'rest'}
function goalsAssists(raw,sides,playerIds,D){const pos={};for(const r of D?.roster||[])pos[r.player]=r.position;const rates=D?.xgRates||{};
 return raw.timeline.filter(e=>e.type==='score_change').map(e=>{const a=(e.assists||[]).find(x=>x.type==='primary')||(e.assists||[])[0];const pid=a&&playerIds[a.id];
  return {id:e.id,clock:e.match_clock||'',score:`${e.home_score}:${e.away_score}`,side:e.competitor,team:sides[e.competitor]?.abbreviation||'',scorer:person(e.scorer)||'–',scorerId:e.scorer?.id,
   assist:a?person(a):'',assistId:a?.id,apos:pid?PL[pos[pid]]||'':'',spos:PL[pos[playerIds[e.scorer?.id]]]||'',zone:e.zone||'unknown',type:ST[e.shot_type]||'',xg:rates[xgKind(e)]?.conv??null}})}
function assistsPanel(rows){const zones=[...new Set(rows.map(r=>r.zone))],people=[...new Set(rows.flatMap(r=>[r.scorer,r.assist]).filter(Boolean))].sort((a,b)=>a.localeCompare(b,'de'));
 const withA=rows.filter(r=>r.assist).length,pairs=new Map();for(const r of rows)if(r.assist){const k=`${r.assist}${r.apos?' ('+r.apos+')':''} → ${r.scorer}`;pairs.set(k,(pairs.get(k)||0)+1)}
 const top=[...pairs].filter(([,n])=>n>=2).sort((a,b)=>b[1]-a[1]).slice(0,4);const opt=(n,l,vals)=>`<label>${l}<select data-ga="${n}"><option value="">alle</option>${vals.map(([v,t])=>`<option value="${esc(v)}">${esc(t)}</option>`).join('')}</select></label>`;
 return `<section class="mr-panel" data-report-view="3" hidden><h3>Tore und Vorlagen</h3><p class="mr-caption">${withA} von ${rows.length} Toren mit erfasster Vorlage. Fehlt eine Vorlage, hat der Datenanbieter keine erfasst. Das heißt nicht, dass es eine Einzelaktion war. Position = Stammposition laut Kader. xG = Trefferwahrscheinlichkeit dieser Wurfart im Ligaschnitt.</p>
 ${top.length?`<p class="mr-caption"><b>Häufigste Verbindungen:</b> ${top.map(([k,n])=>`${esc(k)} (${n})`).join(' · ')}</p>`:''}
 <div class="mr-ga-filters">${opt('side','Team',[['home','Heim'],['away','Gast']])}${opt('has','Vorlage',[['yes','mit Vorlage'],['no','ohne Vorlage']])}${opt('apos','Position Passgeber',Object.values(PL).filter(p=>rows.some(r=>r.apos===p)).map(p=>[p,p]))}${opt('zone','Abschlusszone',zones.map(z=>[z,ZN[z]||z]))}${opt('who','Spieler',people.map(p=>[p,p]))}</div>
 <div class="mr-scroll"><table class="mr-ga"><thead><tr><th>Zeit</th><th>Stand</th><th>Tor</th><th>Vorlage</th><th>Zone</th><th>xG</th></tr></thead><tbody>${rows.map(r=>`<tr data-side="${r.side}" data-has="${r.assist?'yes':'no'}" data-apos="${esc(r.apos)}" data-zone="${esc(r.zone)}" data-who="${esc(r.scorer)}|${esc(r.assist)}"><td>${esc(r.clock)}</td><td>${esc(r.score)}</td><td><b>${esc(r.scorer)}</b><small>${esc(r.team)}${r.spos?' · '+esc(r.spos):''}${r.type?' · '+esc(r.type):''}</small></td><td>${r.assist?`${esc(r.assist)}<small>${esc(r.apos||'Position offen')}</small>`:'<span class="mr-none">–</span>'}</td><td>${esc(ZN[r.zone]||r.zone)}</td><td>${r.xg==null?'–':number.format(Math.round(r.xg*100)/100)}</td></tr>`).join('')}</tbody></table></div><p class="mr-caption" data-ga-count></p></section>`}
function bindAssists(report){const sels=[...report.querySelectorAll('[data-ga]')],rows=[...report.querySelectorAll('.mr-ga tbody tr')],cnt=report.querySelector('[data-ga-count]');
 const apply=()=>{const f=Object.fromEntries(sels.map(s=>[s.dataset.ga,s.value]));let n=0;for(const tr of rows){const d=tr.dataset;const ok=(!f.side||d.side===f.side)&&(!f.has||d.has===f.has)&&(!f.apos||d.apos===f.apos)&&(!f.zone||d.zone===f.zone)&&(!f.who||d.who.split('|').includes(f.who));tr.hidden=!ok;n+=ok}if(cnt)cnt.textContent=`${n} von ${rows.length} Toren angezeigt.`};
 sels.forEach(s=>s.onchange=apply);apply()}

class MatchReports extends HTMLElement {
  async connectedCallback() {
    const token=this.request=(this.request||0)+1;
    this.textContent='Spielberichte werden geladen …';
    try {
      indexPromise??=getJSON(base+'index.json?v=hbl-115').catch(e=>{indexPromise=null;throw e});
      const idx=await indexPromise;
      if(token!==this.request || !this.isConnected) return;
      const selected=this.getAttribute('game')||sample;
      this.innerHTML=`<style>${css}</style><article class="mr"><label>Spielbericht auswählen<select data-game>${idx.map(m=>`<option value="${esc(m.id)}">${dateLabel.format(new Date(m.date))} · ${esc(m.home)} – ${esc(m.away)} (${m.score.join(':')})</option>`).join('')}</select></label><div class="mr" data-report aria-live="polite"></div></article>`;
      const sel=this.querySelector('[data-game]');
      sel.value=idx.some(m=>m.id===selected)?selected:idx[0].id;
      sel.onchange=()=>this.load(sel.value);
      await this.load(sel.value);
    } catch(e) {if(token===this.request)this.textContent=e.message;}
  }
  async load(id) {
    const token=++this.request;
    const report=this.querySelector('[data-report]');
    report.textContent='Spieldaten werden geladen …';
    try {
      const raw=await getJSON(base+encodeURIComponent(id.split(':').pop())+'.json');
      if(token!==this.request||!this.isConnected)return;
      const event=raw.sport_event, status=raw.sport_event_status;
      const sides=Object.fromEntries(event.competitors.map(t=>[t.qualifier,t]));
      const teamStats=[...raw.statistics.totals.competitors].sort((a,b)=>a.qualifier==='home'?-1:b.qualifier==='home'?1:0);
      const goals=scoring(raw.timeline), phases=hotPhases(goals);
      const home=sides.home,away=sides.away;
      const reverse=map=>Object.fromEntries(Object.entries(map||{}).map(([app,source])=>[source,app]));
      const teamIds=reverse(this.profileIds?.teamMap),playerIds=reverse(this.profileIds?.playerMap);
      const teamName=team=>teamIds[team.id]?`<a href="#team/${esc(teamIds[team.id])}">${esc(team.name)}</a>`:esc(team.name);
      const matchTeam=team=>`<div class="mr-match-team">${teamIds[team.id]&&this.renderCrest?this.renderCrest(teamIds[team.id],true):''}<h2>${teamName(team)}</h2></div>`;
      const scorerProfile=goal=> {
        const id=playerIds[goal?.scorer?.id];
        return id?`<a href="#player/${esc(id)}?team=${esc(teamIds[sides[goal.competitor]?.id]||'')}">${esc(person(goal.scorer))} · Spielerprofil</a>`:'';
      };
      const analysis=reportAnalysis(raw.timeline,goals,phases,sides);
      const swingCards=analysis.swings.map(({end,text,lines})=>`<button class="mr-btn" data-at="${end+1}"><strong>${esc(text)}</strong><br>${esc(lines.join(' · '))}</button>`).join('');
      const closing=analysis.close?`<h4>Die letzten fünf Minuten</h4><p>Stand bei 55:00 · ${analysis.start?score(goals[analysis.start-1]):'0:0'} · Endstand ${score(status)}. In dieser Phase lagen höchstens zwei Tore zwischen den Teams oder der Abstand sank auf diesen Wert.</p><ol class="mr-closing">${analysis.closing.map(({e,n})=>`<li><strong>${clock(e)} · ${n?score(goals[n-1]):'0:0'}</strong><br>${esc(actionText(e,sides))}</li>`).join('')}</ol>`:'';
      const half=status.period_scores.find(p=>p.number===1), venue=event.venue;
      const timelineCounts={home:0,away:0};
      for(const g of goals)timelineCounts[g.competitor]++;
      const differs=timelineCounts.home!==status.home_score || timelineCounts.away!==status.away_score;
      const phaseButton=(p,i)=>`<button class="mr-btn mr-scene" data-phase="${i}" type="button" aria-pressed="false"><span class="mr-scene-time">${clock(goals[p.start])}–${clock(goals[p.end])}</span><strong class="mr-scene-score">${p.own}:${p.against}-Lauf</strong><span class="mr-scene-action">${esc(sides[p.side].name)}</span><span class="mr-run-info">${esc(analysis.runs[i])}</span></button>`;
      const teamScore=matchTeamScores(raw,this.scoreData);
      const teamScorePanel=teamScore?`<section class="mr-panel"><h3>Team Score für dieses Spiel</h3><div class="mr-team-scores">
        ${['home','away'].map(side=>{
          const {score:points,baseline}=teamScore.scores.find(row=>row.side===side);
          const delta=Math.round((points-baseline)*10)/10;
          const label=delta>=5?'Über Saisonniveau':delta<=-5?'Unter Saisonniveau':'Auf Saisonniveau';
          return `<div><span>${esc(sides[side].abbreviation)}</span><strong>${number.format(points)} / 100</strong>
            <span>${label}</span><small>Saison ${number.format(baseline)} · ${delta>0?'+':''}${number.format(delta)} Pkt.</small></div>`;
        }).join('')}</div>
        <details><summary>Was hat den Score bestimmt?</summary><table class="mr-score-parts"><thead><tr><th>Bestandteil</th>${['home','away'].map(side=>`<th>${esc(sides[side].abbreviation)}</th>`).join('')}</tr></thead><tbody>${scoreParts.map(([key,label])=>`<tr><th scope="row">${label}</th>${['home','away'].map(side=>{const v=teamScore.scores.find(r=>r.side===side).parts?.[key];return `<td>${Number.isFinite(v)?(Math.round(v*10)>0?'+':'')+number.format(Math.round(v*10)/10||0):'–'}</td>`}).join('')}</tr>`).join('')}</tbody></table>
        <p>Punkte gegenüber einem Spiel im Ligamittel (${number.format(teamScore.method.median)} Punkte). Ab 5 Punkten Abweichung vom eigenen Saisonschnitt gilt die Leistung als über oder unter Saisonniveau.</p><p>${esc(teamScoreMethod(teamScore.method))}</p></details></section>`:'';
      report.innerHTML=`<header class="mr-panel mr-header"><div class="mr-meta">${dateLabel.format(new Date(event.start_time))} · ${timeLabel.format(new Date(event.start_time))} Uhr · ${event.sport_event_context.round.number}. Spieltag</div><div class="mr-matchup">${matchTeam(home)}<div class="mr-result"><span class="mr-meta">Endstand</span><div class="mr-score">${score(status)}</div>${half?`<span class="mr-meta">Halbzeit ${score(half)}</span>`:''}</div>${matchTeam(away)}</div>${venue?`<span class="mr-meta">${esc(venue.name)}</span>`:''}</header>
      ${teamScorePanel}${viewSwitch(['Verlauf','Statistiken','Chronik','Tore & Vorlagen'])}<section class="mr-panel" data-report-view="0"><h3>Torvorsprung im Spielverlauf</h3><p class="mr-caption">Oben führt ${esc(home.abbreviation)}, unten ${esc(away.abbreviation)}. Die markierten Zeitfenster zeigen starke Phasen. Ein Tipp auf eine Szene setzt die Markierung in der Kurve.</p>${chart(goals,phases,sides)}
      <label>Tor auswählen<input type="range" data-goal min="0" max="${goals.length}" step="1" value="${goals.length}"></label><output data-now aria-live="polite"></output><p data-scorer-profile></p>${swingCards?'<h4>Schlüsselszenen · gekippte Spielphasen</h4>'+swingCards:''}${closing}${differs?'<p class="mr-caption">Der offizielle Endstand und die Anzahl der Torereignisse weichen ab. Die Kurve verwendet die gemeldeten Spielstände je Ereignis.</p>':''}
      <h4>Starke Phasen</h4><p class="mr-caption">Mindestens drei Tore Nettovorsprung in höchstens fünf Spielminuten innerhalb einer Halbzeit. Bei überlappenden Läufen erscheint die Phase mit dem größten Torplus.</p>${phases.map(phaseButton).join('')||'<p>Kein Lauf erfüllt diese Schwelle.</p>'}<p data-window></p></section>
      <section class="mr-panel" data-report-view="2" hidden><h3>Torfolge und Ereignisse</h3><details><summary>Alle ${goals.length} Torereignisse</summary><div class="mr-scroll"><table><thead><tr><th>Zeit</th><th>Stand</th><th>Team</th><th>Abschluss</th></tr></thead><tbody>${goals.map((g,i)=>`<tr><td><button type="button" class="mr-score-btn" data-at="${i+1}">${clock(g)}</button></td><td>${score(g)}</td><td>${esc(sides[g.competitor].abbreviation)}</td><td data-detail>${esc(attribute(g))}</td></tr>`).join('')}</tbody></table></div></details><details><summary>Vollständige Chronik · ${raw.timeline.length} Ereignisse</summary><div class="mr-scroll"><table><thead><tr><th>Spieluhr</th><th>Aktion</th><th>Team</th><th>Beteiligte und Details</th></tr></thead><tbody>${raw.timeline.map(e=>`<tr data-event-id="${esc(e.id)}"><td>${esc(clock(e))}</td><td>${esc(types[e.type]||e.type)}</td><td>${esc(sides[e.competitor]?.abbreviation||'–')}</td><td data-detail>${e.home_score!=null?score(e)+' · ':''}${esc(attribute(e))}</td></tr>`).join('')}</tbody></table></div></details></section>
      <section class="mr-panel" data-report-view="1" hidden><h3>Spielstatistiken</h3><details open><summary>Teamvergleich</summary>${statsTable(teamStats)}</details>${teamStats.map(playersTable).join('')}</section>${assistsPanel(goalsAssists(raw,sides,playerIds,this.scoreData))}`;
      const buttons=[...report.querySelectorAll('[data-analysis-view]')];
      bindViewSwitch(buttons,buttons.map((_,i)=>report.querySelector(`[data-report-view="${i}"]`)));bindAssists(report);
      const slider=report.querySelector('[data-goal]'), svg=report.querySelector('[data-chart]'), detail=report.querySelector('[data-window]');
      const max=Math.max(2,...goals.map(g=>Math.abs(g.margin)));
      const setGoal=(n,phaseIndex=-1)=>{
        const g=goals[n-1], time=g?.seconds||0, margin=g?.margin||0;
        slider.value=String(n);
        slider.setAttribute('aria-valuetext',g?clock(g)+' · '+score(g):'Anpfiff · 0:0');
        const x=42+582*time/3600,y=98-150*margin/(2*max);
        const cross=svg.querySelector('[data-cross]'), dot=svg.querySelector('[data-dot]');
        cross.setAttribute('x1',x);cross.setAttribute('x2',x);dot.setAttribute('cx',x);dot.setAttribute('cy',y);
        report.querySelector('[data-now]').textContent=describeGoal(goals,n-1,sides);
        report.querySelector('[data-scorer-profile]').innerHTML=scorerProfile(g);
        for(const b of report.querySelectorAll('.mr-scene[data-at]'))b.setAttribute('aria-pressed',String(phaseIndex<0&&+b.dataset.at===n));
        for(const b of report.querySelectorAll('[data-phase]'))b.setAttribute('aria-pressed',String(+b.dataset.phase===phaseIndex));
        const p=phases[phaseIndex];
        if(!p){detail.textContent='';return;}
        const names=new Map();
        for(const g of goals.slice(p.start,p.end+1))if(g.competitor===p.side&&person(g.scorer))names.set(person(g.scorer),(names.get(person(g.scorer))||0)+1);
        const top=[...names].sort((a,b)=>b[1]-a[1])[0];
        detail.textContent=`${sides[p.side].name} erzielt ${p.own} Tore und kassiert ${p.against}. Der Spielstand wechselt von ${p.start?score(goals[p.start-1]):'0:0'} auf ${score(goals[p.end])}.${top?' Erfolgreich in diesem Lauf: '+top[0]+' ('+top[1]+').':''}`;
      };
      slider.oninput=()=>setGoal(+slider.value);
      svg.onclick=e=>{
        const point=svg.createSVGPoint();point.x=e.clientX;point.y=e.clientY;
        const ctm=svg.getScreenCTM();if(!ctm)return;
        const secs=Math.max(0,Math.min(3600,(point.matrixTransform(ctm.inverse()).x-42)/582*3600));
        let n=0;while(n<goals.length&&goals[n].seconds<=secs)n++;setGoal(n);
      };
      for(const b of report.querySelectorAll('[data-phase]'))b.onclick=()=>{const i=+b.dataset.phase;setGoal(phases[i].end+1,i)};
      for(const b of report.querySelectorAll('[data-at]'))b.onclick=()=>{buttons[0].click();setGoal(+b.dataset.at);report.querySelector('[data-now]').scrollIntoView({block:'center'})};
      setGoal(goals.length);
      const target=new URLSearchParams(location.hash.split('?')[1]).get('event');
      const scene=target && [...report.querySelectorAll('[data-event-id]')].find(row=>row.dataset.eventId===target);
      if(scene){buttons[2].click();scene.closest('details').open=true;scene.style.outline='2px solid currentColor';scene.tabIndex=-1;scene.focus();scene.scrollIntoView({block:'center'});}
    }catch(e){if(token===this.request)report.textContent=e.message}
  }
}
customElements.define('match-reports',MatchReports);
