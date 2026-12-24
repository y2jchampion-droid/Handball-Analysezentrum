// Erweiterte Spielersuche über alle Wettbewerbe (Opel HBL, Champions League, European League, später 2. HBL)
// Stufen je Kennzahl: Perzentil gegen dieselbe Position im selben Wettbewerb (Elite ≥ 90, Überdurchschnittlich ≥ 65,
// Durchschnitt ≥ 35, Unterdurchschnittlich ≥ 10, Schlecht < 10), wie in den Radaren.
import {applyRosterRoles} from './role-overrides.mjs';
import {renderSiteNavigation} from './mobile-navigation.mjs';
import {icon} from './ui-icons.mjs';
import {playerStatus,statusHTML} from './status.mjs';
import {starButton,list as slList,remove as slRemove,update as slUpdate,move as slMove,exportLink,importFrom} from './shortlist.mjs';
const $=s=>document.querySelector(s);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nf=(v,d=1)=>v==null||!Number.isFinite(+v)?'–':new Intl.NumberFormat('de-DE',{minimumFractionDigits:d,maximumFractionDigits:d}).format(v);
const TIERS=[['Schlecht','#b33743'],['Unterdurchschnittlich','#b7631c'],['Durchschnitt','#a47c12'],['Überdurchschnittlich','#24744b'],['Elite','#2563b9']];
const tierOf=p=>p==null?null:p>=90?4:p>=65?3:p>=35?2:p>=10?1:0;
const POS={LW:'Linksaußen',LB:'Rückraum links',CB:'Rückraum Mitte',RB:'Rückraum rechts',RW:'Rechtsaußen',P:'Kreis',G:'Tor'};
const COMPS={hbl:'Opel HBL',cl:'Champions League',el:'European League',hbl2:'2. HBL'};
const ISO2={DNK:'DK',DEU:'DE',GER:'DE',FRA:'FR',ESP:'ES',SWE:'SE',NOR:'NO',ISL:'IS',HUN:'HU',POL:'PL',CRO:'HR',HRV:'HR',SRB:'RS',SLO:'SI',SVN:'SI',MKD:'MK',MNE:'ME',BIH:'BA',POR:'PT',PRT:'PT',AUT:'AT',SUI:'CH',CHE:'CH',NED:'NL',NLD:'NL',BEL:'BE',CZE:'CZ',SVK:'SK',ROU:'RO',BLR:'BY',UKR:'UA',LTU:'LT',LAT:'LV',LVA:'LV',EST:'EE',FIN:'FI',FAR:'FO',FRO:'FO',GRE:'GR',GRC:'GR',TUR:'TR',ITA:'IT',ISR:'IL',EGY:'EG',TUN:'TN',ALG:'DZ',DZA:'DZ',BRA:'BR',ARG:'AR',CHI:'CL',CHL:'CL',CUB:'CU',USA:'US',JPN:'JP',KOR:'KR',QAT:'QA',IRN:'IR',KSA:'SA',SAU:'SA',ANG:'AO',AGO:'AO',CPV:'CV',GBR:'GB',LUX:'LU',GEO:'GE',KOS:'XK',BUL:'BG',BGR:'BG',SUI_:'CH'};
let DN=null;try{DN=new Intl.DisplayNames(['de'],{type:'region'})}catch(e){}
const land=c=>{const k=ISO2[c];try{if(k&&DN)return DN.of(k)}catch(e){}return c||''};
const mins=t=>{const a=/(\d+)M/.exec(t||''),b=/([\d.]+)S/.exec(t||'');return (a?+a[1]:0)+(b?+b[1]/60:0)};
const age=dob=>{if(!dob)return null;const b=new Date(String(dob).slice(0,10)+'T12:00:00Z'),n=new Date();let a=n.getUTCFullYear()-b.getUTCFullYear();if(n.getUTCMonth()<b.getUTCMonth()||n.getUTCMonth()===b.getUTCMonth()&&n.getUTCDate()<b.getUTCDate())a--;return Number.isFinite(a)?a:null};
const norm=s=>String(s||'').normalize('NFKD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/[^a-z]/g,'');

// Kennzahlen: key, Label, Feld/TW, Richtung, Format
const METRICS=[
 ['perf','Leistungswert (Ø HPI / 7S-Index)','both',1,v=>nf(v)],
 ['perfAdj','Leistung bereinigt (HBL-Niveau)','both',1,v=>nf(v)],
 ['potential','Potenzial (hochgerechnet auf 25 Jahre)','both',1,v=>nf(v)],
 ['goals','Tore (pro 60 Min. bzw. Spiel)','field',1,v=>nf(v,2)],
 ['goalsTot','Tore gesamt','field',1,v=>nf(v,0)],
 ['quote','Wurfquote','field',1,v=>nf(v)+' %'],
 ['posQuote','Wurfquote positionsspezifische Zone (Außen, Kreis, Rückraum)','field',1,v=>nf(v)+' %'],
 ['assists','Assists (pro 60 Min. bzw. Spiel)','field',1,v=>nf(v,2)],
 ['crunch','Crunch Time (nur HBL und 2. HBL)','field',1,v=>nf(v)],
 ['xgDiff','Abschlussqualität: Tore − xG','field',1,v=>(v>0?'+':'')+nf(v)],
 ['m7q','7m-Quote','field',1,v=>nf(v)+' %'],
 ['fb','Gegenstoßtore (pro 60 Min. bzw. Spiel)','field',1,v=>nf(v,2)],
 ['steals','Ballgewinne (pro 60 Min. bzw. Spiel)','field',1,v=>nf(v,2)],
 ['blocks','Blocks (pro 60 Min. bzw. Spiel)','field',1,v=>nf(v,2)],
 ['tf','Wenig technische Fehler','field',-1,v=>nf(v,2)],
 ['susp','Wenig Zeitstrafen','field',-1,v=>nf(v,2)],
 ['svq','Paradenquote','keeper',1,v=>nf(v)+' %'],
 ['prev','Tore verhindert pro 60 Min.','keeper',1,v=>(v>0?'+':'')+nf(v,2)],
 ['saves','Paraden pro 60 Min.','keeper',1,v=>nf(v,1)]];

let ALL=null;const st={hbl:true,pos:'',comps:{hbl:true,cl:true,el:true,hbl2:true},talent:false,talentMax:23,tall:false,tallMin:190,contract:false,avail:false,minGames:3,q:'',crit:{},sort:'perfAdj',cols:[]};
async function j(u){try{const r=await fetch(u,{cache:'no-cache'});return r.ok?await r.json():null}catch(e){return null}}

function hblRows(m,xg,bios,contracts,comp='hbl'){
 const TM=Object.fromEntries(m.teams.map(t=>[t.id,t])),PL=Object.fromEntries(m.players.map(p=>[p.id,{...bios?.[p.id],...p}]));
 const pos=Object.fromEntries(m.roster.map(r=>[r.team+'|'+r.player,r.position]));
 const hpi=new Map(m.hpi.map(h=>[h.team.dc_id+'|'+h.dc_id,h])),cr=new Map(m.crunch.map(c=>[c.team.dc_id+'|'+c.dc_id,c.crunchtime]));
 const XP=Object.fromEntries((xg?.players||[]).map(p=>[p.team+'|'+p.id,p])),XK=Object.fromEntries((xg?.keepers||[]).map(p=>[p.team+'|'+p.id,p]));
 const ctr=new Set();for(const [tn,ns] of Object.entries(contracts?.teams||{})){const t=m.teams.find(t=>norm(t.name)===norm(tn));if(t)ns.forEach(n=>ctr.add(t.id+'|'+norm(n)))}
 const out=[];
 for(const [arr,keeper] of [[m.field,false],[m.keeper,true]])for(const r of arr){const p=PL[r.player],t=TM[r.team];if(!p||!t)continue;const s=r.stats||{},key=r.team+'|'+r.player,ps=pos[key]||(keeper?'G':null);if(keeper!==(ps==='G'))continue;
  const mn=mins(s.timeOnPlayingField),noMin=!(mn>0),gm=s.games||0,per=v=>v==null?null:noMin?(gm>0?v/gm:null):60*v/mn,h=hpi.get(key),c=cr.get(key),x=XP[key],k=XK[key];
  const pq=ps==='LW'||ps==='RW'?s.wingShootingAccuracy:ps==='P'?s.pivotShootingAccuracy:['LB','CB','RB'].includes(ps)?s.nineMetreShootingAccuracy:null;
  const last=String(p.name).trim().split(/\s+/).at(-1);
  out.push({comp,id:r.player,name:String(p.name).replace(/\s+/g,' '),team:t.name,logo:`assets/crests/${t.id}.png`,photo:p.image?`assets/players/${r.player}.webp`:null,pos:ps,keeper,age:age(p.dob),height:p.heightCm||null,nat:land(p.nationality),
   tid:t.id,mix:(()=>{const G=(s.fieldGoalsScored??((s.goalsScored||0)-(s.sevenMetreGoalsScored||0)))||0;if(G<10)return null;const w=s.wingGoalsScored||0,b=(s.nineMetreGoalsScored||0)+(s.backCourtGoalsScored||0),f=s.fastBreakGoalsScored||0;return {wing:w/G,back:b/G,fb:f/G,near:Math.max(0,G-w-b-f)/G}})(),games:s.games||0,minutes:mn,eligible:noMin?gm>=3:mn>=120,basis:noMin?'Spiel':'60 Min.',contract:ctr.has(r.team+'|'+norm(last)),link:`./${comp==='hbl2'?'?league=hbl2':''}#player/${r.player}`,status:(()=>{try{return comp==='hbl'?playerStatus(m,r.team,r.player):[]}catch(e){return []}})(),
   v:{perf:h?.index?.avg??null,goals:per(s.goalsScored),goalsTot:s.goalsScored??null,quote:(s.shots||0)>=5?s.shootingAccuracy:null,posQuote:pq??null,assists:per(s.assists),crunch:c&&c.matchdays>=3?c.avg:null,
    xgDiff:x?per(x.diff):null,m7q:(s.sevenMetreGoalsScored||0)>=2?s.sevenMetreShootingAccuracy??null:null,fb:per(s.fastBreakGoalsScored),steals:per(s.steals),blocks:per(s.blocks),tf:per(s.technicalFaults),susp:per(s.twoMinuteSuspensions),
    svq:keeper?s.goalKeeperSaveAccuracy:null,prev:keeper&&k?per(k.prevented):null,saves:keeper?per(s.goalKeeperShotsSaved):null},
   g:(()=>{const pg=v=>v==null||!gm?null:v/gm;return {goals:pg(s.goalsScored),assists:pg(s.assists),xgDiff:x?pg(x.diff):null,fb:pg(s.fastBreakGoalsScored),steals:pg(s.steals),blocks:pg(s.blocks),tf:pg(s.technicalFaults),susp:pg(s.twoMinuteSuspensions),prev:keeper&&k?pg(k.prevented):null,saves:keeper?pg(s.goalKeeperShotsSaved):null}})()})}
 return out}
function ecRows(d,key){
 const T=Object.fromEntries(d.teams.map(t=>[t.id,t]));const out=[];
 for(const p of d.players){const t=T[p.team];if(!t)continue;const s=p.stats||{},g=p.games||1,k=p.k||{},keeper=!!p.keeper,km=p.kMin||0;
  const ps=p.pos||(keeper?'G':null),ty=p.types||{},q=(a)=>a&&a[0]>=3?100*a[1]/a[0]:null;
  const pqA=ps==='LW'||ps==='RW'?ty.wing:ps==='P'?[(ty.pivot?.[0]||0)+(ty.pivotPos?.[0]||0),(ty.pivot?.[1]||0)+(ty.pivotPos?.[1]||0)]:['LB','CB','RB'].includes(ps)?ty.back:null;
  const per=v=>v==null?null:v/g,p60=v=>v==null||km<=0?null:60*v/km;const shots=s.shots||0,goals=s.goals_scored||0,m7s=ty.sevenMetre;
  out.push({comp:key,id:p.id,name:String(p.name).includes(',')?p.name.split(', ').reverse().join(' '):p.name,team:t.ehfName||t.name,logo:t.hbl?`assets/crests/${t.hbl}.png`:t.logo||null,photo:p.photo||null,pos:ps,keeper,age:age(p.dob),height:p.height||null,nat:land(p.cc)||p.nat,
   mix:(()=>{const g1=a=>a?.[1]||0;const w=g1(ty.wing),b=g1(ty.back),f=g1(ty.fastBreak),n=g1(ty.pivot)+g1(ty.pivotPos)+g1(ty.breakthrough),G=w+b+f+n;return G<10?null:{wing:w/G,back:b/G,fb:f/G,near:n/G}})(),games:p.games,minutes:keeper?km:null,eligible:keeper?km>=120:p.games>=3,basis:keeper?'60 Min.':'Spiel',contract:false,link:`./?league=ec#${key}/player/${encodeURIComponent(p.id)}`,
   v:{perf:p.s7,goals:keeper?null:per(goals),goalsTot:keeper?null:goals,quote:shots>=5?100*goals/shots:null,posQuote:q(pqA),assists:keeper?null:per(s.assists||0),crunch:null,
    xgDiff:shots?per(goals-(p.xg||0)):null,m7q:q(m7s),fb:per(ty.fastBreak?.[1]||0),steals:per(s.steals||0),blocks:per(s.blocks||0),tf:keeper?p60(s.technical_fouls||0):per(s.technical_fouls||0),susp:per(s.suspensions||0),
    svq:keeper&&(k.paraden+k.gegentore)>0?100*k.paraden/(k.paraden+k.gegentore):null,prev:keeper?p60(k.verhindert):null,saves:keeper?p60(k.paraden):null},
   g:keeper?{tf:per(s.technical_fouls||0),prev:per(k.verhindert),saves:per(k.paraden)}:{}})}
 return out}
const HBLSCALE=new Set(['perfAdj','potential']);let ADJ={offset:{hbl:0,cl:0,el:4,hbl2:6},growthPerYear:.8,peakAge:25,countPerPoint:.05,quotePerPoint:.9};
const COUNTS=['goals','goalsTot','assists','xgDiff','fb','steals','blocks','prev','saves','crunch'],QUOTES=['quote','posQuote','m7q','svq'],PERGAME=['goals','assists','xgDiff','fb','steals','blocks','tf','susp','prev','saves'];
// Werte auf HBL-Niveau: einheitlich pro Spiel, Mengen geteilt durch (1 + countPerPoint·Abzug), Quoten minus quotePerPoint·Abzug Prozentpunkte; Rang gegen die HBL derselben Position
function hblScale(rows){
 for(const r of rows){const d=ADJ.offset[r.comp]||0,f=1+(ADJ.countPerPoint||0)*d,q=(ADJ.quotePerPoint||0)*d,h={...r.vOwn};
  for(const k of PERGAME)if(r.g&&k in r.g)h[k]=r.g[k];
  for(const k of COUNTS)if(h[k]!=null)h[k]=h[k]/f;for(const k of QUOTES)if(h[k]!=null)h[k]=Math.max(0,h[k]-q);
  if(r.comp==='cl'||r.comp==='el')h.steals=null; // Ballgewinne im Europapokal kaum erfasst (EL: 69 % Nullwerte)
  r.vH=h;r.pH={}}
 const pool={};for(const r of rows)if(r.comp==='hbl'&&r.eligible)(pool[r.keeper?'G':r.pos||'?']=pool[r.keeper?'G':r.pos||'?']||[]).push(r);
 for(const r of rows){const pl=pool[r.keeper?'G':r.pos||'?']||[];for(const [k,,,dir] of METRICS){const v=r.vH[k];if(HBLSCALE.has(k)||k==='perf'){r.pH[k]=r.pOwn[k];continue}
  const vals=pl.map(x=>x.vH[k]).filter(v=>v!=null&&Number.isFinite(v));if(!r.eligible||v==null||!Number.isFinite(v)||vals.length<5){r.pH[k]=null;continue}let lo=0,eq=0;for(const x of vals){if(Math.abs(x-v)<1e-9)eq++;else if((v-x)*dir>0)lo++}r.pH[k]=100*(lo+.5*eq)/vals.length}}
 return rows}
function applyMode(){for(const r of ALL){r.v=st.hbl?r.vH:r.vOwn;r.p=st.hbl?r.pH:r.pOwn}}
function adjust(rows){for(const r of rows){const p=r.v.perf;if(p==null){r.v.perfAdj=null;r.v.potential=null;continue}const a=p-(ADJ.offset[r.comp]||0);r.v.perfAdj=a;r.v.potential=r.age!=null?a+ADJ.growthPerYear*Math.max(0,ADJ.peakAge-r.age):null}return rows}
function rank(rows){ // Perzentile je Wettbewerb + Position (Torhüter getrennt); bereinigte Werte gegen die HBL derselben Position
 const groups={};for(const r of rows)(groups[r.comp+'|'+(r.keeper?'G':r.pos||'?')]=groups[r.comp+'|'+(r.keeper?'G':r.pos||'?')]||[]).push(r);
 const hblPool={};for(const r of rows)if(r.comp==='hbl'&&r.eligible&&r.v.perf!=null)(hblPool[r.keeper?'G':r.pos||'?']=hblPool[r.keeper?'G':r.pos||'?']||[]).push(r.v.perf);
 for(const g of Object.values(groups)){const el=g.filter(r=>r.eligible);const pk=g[0]?(g[0].keeper?'G':g[0].pos||'?'):'?';for(const [k,,,dir] of METRICS){const vals=HBLSCALE.has(k)?(hblPool[pk]||[]):el.map(r=>r.v[k]).filter(v=>v!=null&&Number.isFinite(v));
  for(const r of g){const v=r.v[k];r.p=r.p||{};if(!r.eligible||v==null||!Number.isFinite(v)||vals.length<5){r.p[k]=null;continue}let lo=0,eq=0;for(const x of vals){if(Math.abs(x-v)<1e-9)eq++;else if((v-x)*dir>0)lo++}r.p[k]=100*(lo+.5*eq)/vals.length}}}
 return rows}

function filtered(){const act=Object.entries(st.crit).filter(([,c])=>c.on);return ALL.filter(r=>st.comps[r.comp]).filter(r=>st.pos==='FIELD'?!r.keeper:st.pos?r.pos===st.pos||(st.pos==='G'&&r.keeper):true)
 .filter(r=>r.games>=st.minGames).filter(r=>!st.q||norm(r.name).includes(norm(st.q))).filter(r=>!st.talent||r.age!=null&&r.age<=st.talentMax).filter(r=>!st.tall||r.height!=null&&r.height>=st.tallMin).filter(r=>!st.contract||r.contract).filter(r=>!st.avail||!(r.status||[]).some(x=>x.k==='out'))
 .filter(r=>act.every(([k,c])=>{const t=tierOf(r.p?.[k]);return t!=null&&t>=c.from&&t<=c.to}))}
const chip=(r,k)=>{const m=METRICS.find(x=>x[0]===k),v=r.v[k],t=tierOf(r.p?.[k]);if(v==null)return '<span class="ss-na">–</span>';return `<span class="ss-chip" style="--c:${t==null?'#9a9a9a':TIERS[t][1]}" title="${t==null?'nicht bewertbar':TIERS[t][0]+' · P'+Math.round(r.p[k])}">${m[4](v)}</span>`};
const DEF={hbl:true,pos:'',comps:{hbl:true,cl:true,el:true,hbl2:true},talent:false,talentMax:23,tall:false,tallMin:190,contract:false,avail:false,minGames:3,q:'',crit:{},sort:'perfAdj',cols:[]};
const EXTRA=[['comp','Wettbewerb'],['height','Größe'],['games','Spiele'],['perf','Leistungswert'],['potential','Potenzial']];
const SKEY='7s-search-v1';
function saveSt(){try{localStorage.setItem(SKEY,JSON.stringify({...st,sheet:undefined}))}catch(e){}}
function loadSt(){try{const o=JSON.parse(localStorage.getItem(SKEY)||'null');if(o)Object.assign(st,{...DEF,...o,comps:{...DEF.comps,...(o.comps||{})},crit:o.crit||{},cols:o.cols||[]})}catch(e){}}
const mlabel=k=>(METRICS.find(m=>m[0]===k)?.[1]||k).replace(/ \(.*\)$/,'').replace('Wurfquote positionsspezifische Zone','Positionsquote').replace('Abschlussqualität: Tore − xG','Tore − xG');
function chips(){const out=[],T=TIERS.map(t=>t[0]);
 if(st.pos)out.push(['pos',`Position: ${st.pos==='FIELD'?'Feldspieler':POS[st.pos]}`]);
 if(st.q)out.push(['q',`Name: ${st.q}`]);
 for(const [k,l] of Object.entries(COMPS))if(!st.comps[k]&&ALL.some(r=>r.comp===k))out.push(['comp:'+k,`ohne ${l}`]);
 if(!st.hbl)out.push(['hbl','Ohne HBL-Umrechnung']);
 if(st.minGames!==DEF.minGames)out.push(['minGames',`mind. ${st.minGames} Einsätze`]);
 if(st.talent)out.push(['talent',`bis ${st.talentMax} Jahre`]);
 if(st.tall)out.push(['tall',`ab ${st.tallMin} cm`]);if(st.avail)out.push(['avail','nur verfügbar']);
 if(st.contract)out.push(['contract','Vertrag bis 2027']);
 for(const [k,c] of Object.entries(st.crit))if(c.on)out.push(['crit:'+k,`${mlabel(k)}: ${c.from===c.to?T[c.from]:T[c.from]+' bis '+T[c.to]}`]);
 return out}
function dropChip(id){if(id.startsWith('comp:'))st.comps[id.slice(5)]=true;else if(id.startsWith('crit:'))delete st.crit[id.slice(5)];else if(id==='hbl'){st.hbl=true;applyMode()}else st[id]=DEF[id]}
function render(){const res=filtered(),act=Object.entries(st.crit).filter(([,c])=>c.on).map(([k])=>k);
 const keeperMode=st.pos==='G';const showM=METRICS.filter(m=>m[2]==='both'||(keeperMode?m[2]==='keeper':m[2]==='field'||!st.pos));
 const metricCols=[...new Set(['perfAdj',...(METRICS.some(m=>m[0]===st.sort)&&st.sort!=='perfAdj'?[st.sort]:[]),...act,...st.cols.filter(k=>METRICS.some(m=>m[0]===k))])];
 const extra=st.cols.filter(k=>['comp','height','games'].includes(k));
 const sel=(name,val,opts)=>`<select data-s="${name}">${opts.map(([v,l])=>`<option value="${v}" ${String(v)===String(val)?'selected':''}>${l}</option>`).join('')}</select>`;
 const tierOpts=TIERS.map((t,i)=>[i,t[0]]);const dir=METRICS.find(m=>m[0]===st.sort)?.[3]||1;
 const sorted=res.slice().sort((a,b)=>(b.v[st.sort]??-1e9)*dir-(a.v[st.sort]??-1e9)*dir);
 const ch=chips();
 $('#main').innerHTML=`<div class="page-head"><div><div class="eyebrow">SPIELERSUCHE · ALLE WETTBEWERBE</div><h1>Spielersuche</h1><p>Alle Filter liegen gesammelt hinter „Filter“. Aktive Filter stehen als Chips darunter und lassen sich einzeln entfernen.</p></div></div>
 <section class="card ss-bar"><div class="ss-barrow"><input type="search" data-s="q" value="${esc(st.q)}" placeholder="Spieler suchen …" aria-label="Spieler suchen">
  <button type="button" class="btn ss-fbtn" data-open>Filter${ch.length?` <span class="ss-badge">${ch.length}</span>`:''}</button></div>
  <div class="ss-barrow"><label class="ss-sortl">Sortieren nach ${sel('sort',st.sort,METRICS.filter(m=>showM.includes(m)).map(m=>[m[0],mlabel(m[0])]))}</label></div>
  ${ch.length?`<div class="ss-chips">${ch.map(([id,l])=>`<button type="button" class="ss-fchip" data-drop="${esc(id)}" aria-label="Filter entfernen: ${esc(l)}">${esc(l)}<span aria-hidden="true">×</span></button>`).join('')}<button type="button" class="ss-fchip ss-reset" data-reset>Alle zurücksetzen</button></div>`:''}</section>
 <div class="ss-sheet${st.sheet?' open':''}" ${st.sheet?'':'hidden'}><div class="ss-scrim" data-close></div><section class="ss-panel" role="dialog" aria-label="Filter"><div class="ss-phead"><h2>Filter</h2><button type="button" class="btn small" data-close>Fertig · ${res.length} Treffer</button></div>
  <div class="ss-top"><label>Position ${sel('pos',st.pos,[['','Alle'],['FIELD','Alle Feldspieler'],...Object.entries(POS)])}</label>
  <label>Mind. Einsätze ${sel('minGames',st.minGames,[1,2,3,4,6,8,10].map(n=>[n,n]))}</label></div>
  <h3>Wettbewerbe</h3><div class="ss-comps">${Object.entries(COMPS).filter(([k])=>ALL.some(r=>r.comp===k)).map(([k,l])=>`<label class="ss-cb"><input type="checkbox" data-comp="${k}" ${st.comps[k]?'checked':''}> ${l}</label>`).join('')}</div>
  <h3>Profil</h3><div class="ss-crit">
   <div class="ss-row ss-wide"><label class="ss-cb"><input type="checkbox" data-s="hbl" ${st.hbl?'checked':''}> <b>Alle Werte auf HBL-Niveau umrechnen</b></label><span class="ss-note">${st.hbl?`pro Spiel, Rang gegen die HBL derselben Position`:'Rang im eigenen Wettbewerb'}</span></div>
   <div class="ss-row"><label class="ss-cb"><input type="checkbox" data-s="talent" ${st.talent?'checked':''}> Talent</label><span>höchstens <input type="number" data-s="talentMax" value="${st.talentMax}" min="16" max="40"> Jahre</span></div>
   <div class="ss-row"><label class="ss-cb"><input type="checkbox" data-s="tall" ${st.tall?'checked':''}> Groß</label><span>mindestens <input type="number" data-s="tallMin" value="${st.tallMin}" min="160" max="220"> cm</span></div>
   <div class="ss-row"><label class="ss-cb"><input type="checkbox" data-s="contract" ${st.contract?'checked':''}> Vertrag läuft 2027 aus</label><span class="ss-note">nur 1. HBL</span></div>
   <div class="ss-row"><label class="ss-cb"><input type="checkbox" data-s="avail" ${st.avail?'checked':''}> Nur verfügbare Spieler</label><span class="ss-note">ohne „nicht im Kader“, nur 1. HBL</span></div></div>
  <h3>Kennzahlen <small>Stufe von … bis</small></h3><div class="ss-crit">
   ${showM.map(([k])=>{const c=st.crit[k]||{on:false,from:2,to:4};return `<div class="ss-row"><label class="ss-cb"><input type="checkbox" data-crit="${k}" ${c.on?'checked':''}> ${esc(mlabel(k))}</label><span>${`<select data-from="${k}" aria-label="von">${tierOpts.map(([i,t])=>`<option value="${i}" ${c.from==i?'selected':''}>${t}</option>`).join('')}</select>`} – ${`<select data-to="${k}" aria-label="bis">${tierOpts.map(([i,t])=>`<option value="${i}" ${c.to==i?'selected':''}>${t}</option>`).join('')}</select>`}</span></div>`}).join('')}</div>
  <h3>Weitere Spalten in der Liste</h3><div class="ss-comps">${[...EXTRA,...showM.filter(m=>!['perf','perfAdj','potential'].includes(m[0])).map(m=>[m[0],mlabel(m[0])])].map(([k,l])=>`<label class="ss-cb"><input type="checkbox" data-col="${k}" ${st.cols.includes(k)?'checked':''}> ${esc(l)}</label>`).join('')}</div>
  <details class="ss-how"><summary>Wie wird gerechnet?</summary><p class="ss-note"><b>Bereinigung:</b> Leistung bereinigt = Leistungswert minus Wettbewerbsabzug (HBL und CL 0, European League ${nf(ADJ.offset.el,0)}, 2. HBL ${nf(ADJ.offset.hbl2,0)}). Potenzial = bereinigter Wert plus ${nf(ADJ.growthPerYear)} pro Jahr bis ${ADJ.peakAge} Jahre. Beim Umrechnen auf HBL-Niveau werden Mengen durch ${nf(1+ADJ.countPerPoint*ADJ.offset.el,2)} (EL) bzw. ${nf(1+ADJ.countPerPoint*ADJ.offset.hbl2,2)} (2. HBL) geteilt und Quoten um ${nf(ADJ.quotePerPoint*ADJ.offset.el)} bzw. ${nf(ADJ.quotePerPoint*ADJ.offset.hbl2)} Prozentpunkte gesenkt. Technische Fehler und Zeitstrafen bleiben unverändert.</p>
  <p class="ss-note"><b>Stufen:</b> Perzentilrang gegen dieselbe Position (Elite ab 90, überdurchschnittlich ab 65, Durchschnitt ab 35, unterdurchschnittlich ab 10). Bewertet ab 120 Minuten bzw. 3 Einsätzen. Hat ein Spieler für ein angekreuztes Kriterium keinen Wert, fällt er heraus.</p></details>
  <div class="ss-pfoot"><button type="button" class="btn light small" data-reset>Alle zurücksetzen</button><button type="button" class="btn small" data-close>${res.length} Treffer anzeigen</button></div></section></div>
 <section class="card"><div class="card-head"><div><h2>${res.length} Spieler gefunden</h2><p>Sortiert nach ${esc(mlabel(st.sort))} · Tipp auf eine Spalte sortiert</p></div></div><div class="table-scroll"><table class="ec-table ss-table"><thead><tr><th>Spieler</th><th>Pos.</th><th class="num">Alter</th>${extra.map(k=>`<th class="${k==='comp'?'':'num'}">${esc(EXTRA.find(e=>e[0]===k)[1])}</th>`).join('')}${metricCols.map(k=>`<th class="num ${st.sort===k?'sorted':''}" data-sort="${k}">${esc(mlabel(k))}</th>`).join('')}</tr></thead><tbody>
 ${sorted.slice(0,300).map(r=>`<tr><td><span class="ss-namecell">${starButton({comp:r.comp,id:r.id,name:r.name,team:r.team,pos:r.keeper?'G':r.pos||''},'sl-mini')}<a class="ec-link" href="${esc(r.link)}">${r.photo?`<img class="ec-thumb" src="${esc(r.photo)}" alt="" loading="lazy">`:''}${esc(r.name)}</a>${statusHTML(r.status||[],esc,true)}<a class="sim-link" href="#aehnlich?k=${encodeURIComponent(r.comp+'|'+r.id)}" title="Ähnliche Spieler" aria-label="Ähnliche Spieler zu ${esc(r.name)}">≈</a></span><div class="ss-team">${r.logo?`<img class="ec-crest" src="${esc(r.logo)}" alt="" loading="lazy" onerror="this.remove()">`:''}${esc(r.team)}${r.comp!=='hbl'?` · ${({cl:'CL',el:'EL',hbl2:'2. HBL'})[r.comp]}`:''}${r.contract?' <span class="ec-hbl">2027</span>':''}</div></td><td title="${esc(POS[r.pos]||'')}">${({LW:'LA',LB:'RL',CB:'RM',RB:'RR',RW:'RA',P:'KM',G:'TW'})[r.keeper?'G':r.pos]||'–'}</td><td class="num">${r.age??'–'}</td>${extra.map(k=>`<td class="${k==='comp'?'':'num'}">${k==='comp'?COMPS[r.comp]:k==='height'?(r.height?r.height+' cm':'–'):r.games}</td>`).join('')}${metricCols.map(k=>`<td class="num">${chip(r,k)}</td>`).join('')}</tr>`).join('')}
 </tbody></table>${res.length?'':'<div class="empty">Kein Spieler erfüllt alle Filter. Einen Chip oben entfernen oder Stufen erweitern.</div>'}${res.length>300?'<div class="empty">Die ersten 300 Treffer werden angezeigt.</div>':''}</div></section>
 <div class="ss-legend">${TIERS.map(([l,c])=>`<span><i style="background:${c}"></i>${l}</span>`).join('')}<span><i style="background:#9a9a9a"></i>nicht bewertbar</span></div>`;
 document.body.classList.toggle('ss-locked',!!st.sheet);saveSt();bind()}
function bind(){const m=$('#main');const re=()=>{const y=m.querySelector('.ss-panel')?.scrollTop;render();if(y!=null){const p=m.querySelector('.ss-panel');if(p)p.scrollTop=y}};
 m.querySelectorAll('[data-s]').forEach(el=>el.addEventListener(el.type==='search'?'input':'change',()=>{const k=el.dataset.s;st[k]=el.type==='checkbox'?el.checked:el.type==='number'||k==='minGames'?+el.value:el.value;if(k==='hbl')applyMode();
  if(el.type==='search'){const pos=el.selectionStart;re();const n=m.querySelector('[data-s="q"]');n.focus();try{n.setSelectionRange(pos,pos)}catch(e){}}else re()}));
 m.querySelectorAll('[data-comp]').forEach(el=>el.onchange=()=>{st.comps[el.dataset.comp]=el.checked;re()});
 m.querySelectorAll('[data-col]').forEach(el=>el.onchange=()=>{const k=el.dataset.col;st.cols=el.checked?[...st.cols,k]:st.cols.filter(x=>x!==k);re()});
 m.querySelectorAll('[data-crit]').forEach(el=>el.onchange=()=>{const k=el.dataset.crit;st.crit[k]={...(st.crit[k]||{from:2,to:4}),on:el.checked};re()});
 m.querySelectorAll('[data-from],[data-to]').forEach(el=>el.onchange=()=>{const k=el.dataset.from||el.dataset.to,c=st.crit[k]||{on:true,from:2,to:4};c[el.dataset.from?'from':'to']=+el.value;c.on=true;if(c.from>c.to)[c.from,c.to]=[c.to,c.from];st.crit[k]=c;re()});
 m.querySelectorAll('[data-sort]').forEach(th=>th.onclick=()=>{st.sort=th.dataset.sort;render()});
 m.querySelectorAll('[data-drop]').forEach(b=>b.onclick=()=>{dropChip(b.dataset.drop);render()});
 m.querySelectorAll('[data-open]').forEach(b=>b.onclick=()=>{st.sheet=true;render();m.querySelector('.ss-panel')?.focus?.()});
 m.querySelectorAll('[data-close]').forEach(b=>b.onclick=()=>{st.sheet=false;render()});
 m.querySelectorAll('[data-reset]').forEach(b=>b.onclick=()=>{const keep=st.sheet;Object.assign(st,JSON.parse(JSON.stringify(DEF)),{sheet:keep});applyMode();render()});
 document.onkeydown=e=>{if(e.key==='Escape'&&st.sheet){st.sheet=false;render()}}}


// Ähnliche Spieler: gleiche Positionsgruppe, Abstand über Prozentränge (HBL-Niveau) und Torverteilung
const SIMF={field:['goals','assists','quote','posQuote','fb','steals','blocks','tf','perfAdj'],keeper:['svq','saves','prev','perfAdj']};
const MIXL={wing:'Außen',back:'Rückraum',near:'Nahwurf/Durchbruch/Kreis',fb:'Gegenstoß'};
function simGroup(r){return r.keeper?'G':['LW','RW'].includes(r.pos)?'W':['LB','CB','RB'].includes(r.pos)?'B':r.pos||'?'}
function similar(t,pool){const fs=SIMF[t.keeper?'keeper':'field'];const out=[];
 for(const r of pool){if(r===t||r.id===t.id&&r.comp===t.comp||simGroup(r)!==simGroup(t)||!r.eligible)continue;let d=0,w=0;
  for(const k of fs){const a=t.pH?.[k],b=r.pH?.[k];if(a==null||b==null)continue;const wt=k==='perfAdj'?2.5:1;d+=wt*(a-b)**2;w+=wt}
  if(!t.keeper&&t.mix&&r.mix)for(const k of Object.keys(MIXL)){d+=1.2*(100*(t.mix[k]-r.mix[k]))**2;w+=1.2}
  if(w<4)continue;const rms=Math.sqrt(d/w);out.push({r,sim:Math.max(0,Math.round(100-rms*1.6)),rms})}
 return out.sort((a,b)=>a.rms-b.rms)}
const sim={comps:{hbl:true,cl:true,el:true,hbl2:true},maxAge:'',other:true};
function renderSimilar(){const key=decodeURIComponent((location.hash.split('?k=')[1]||''));const [c,...rest]=key.split('|');const id=rest.join('|');
 const t=ALL.find(r=>r.comp===c&&r.id===id);
 if(!t){$('#main').innerHTML=`<section class="card"><div class="empty">Spieler nicht gefunden. In der <a href="#suche">Spielersuche</a> auf „≈ Ähnliche“ tippen.</div></section>`;return}
 const all=similar(t,ALL).filter(x=>sim.comps[x.r.comp]&&(!sim.maxAge||x.r.age!=null&&x.r.age<=+sim.maxAge)&&(!sim.other||x.r.team!==t.team)).slice(0,20);
 const mixTxt=r=>r.mix?Object.entries(MIXL).map(([k,l])=>`${l} ${Math.round(100*r.mix[k])} %`).join(' · '):'Torverteilung: zu wenige Tore';
 const cmp=x=>t.comp==='hbl'&&x.r.comp==='hbl'&&t.tid&&x.r.tid?`<a class="btn light small" href="./#compare?left=${encodeURIComponent(t.id)}&team=${encodeURIComponent(t.tid)}&right=${encodeURIComponent(x.r.id+'|'+x.r.tid)}">Vergleichen</a>`:'';
 $('#main').innerHTML=`<div class="page-head"><div><div class="eyebrow">SPIELERSUCHE · ÄHNLICHE SPIELER</div><h1>Spieler wie ${esc(t.name)}</h1><p>Gleiche Positionsgruppe, verglichen über Prozentränge auf HBL-Niveau${t.keeper?'':' und die Verteilung der Tore nach Wurfart'}. 100 % = identisches Profil.</p></div></div>
 <section class="card sim-target"><div class="sim-who">${starButton({comp:t.comp,id:t.id,name:t.name,team:t.team,pos:t.keeper?'G':t.pos||''},'sl-mini')}<a class="ec-link" href="${esc(t.link)}"><b>${esc(t.name)}</b></a><span class="ss-team">${esc(t.team)} · ${COMPS[t.comp]} · ${esc(POS[t.pos]||'–')}${t.age!=null?' · '+t.age+' J.':''}</span></div>
  <div class="sim-mix">${t.keeper?'':esc(mixTxt(t))}</div>
  <div class="ss-chips">${Object.entries(COMPS).map(([k,l])=>`<label class="ss-cb"><input type="checkbox" data-simc="${k}" ${sim.comps[k]?'checked':''}> ${l}</label>`).join('')}
  <label class="ss-sortl">Alter bis <select data-sima>${[['','alle'],[21,21],[23,23],[25,25],[28,28]].map(([v,l])=>`<option value="${v}" ${String(v)===String(sim.maxAge)?'selected':''}>${l}</option>`).join('')}</select></label>
  <label class="ss-cb"><input type="checkbox" data-simo ${sim.other?'checked':''}> nur andere Teams</label></div></section>
 <section class="card"><div class="table-scroll"><table class="ec-table ss-table"><thead><tr><th>Spieler</th><th class="num">Ähnlichkeit</th><th class="num">Alter</th><th class="num">Leistung</th></tr></thead><tbody>
 ${all.map(x=>`<tr><td><span class="ss-namecell">${starButton({comp:x.r.comp,id:x.r.id,name:x.r.name,team:x.r.team,pos:x.r.keeper?'G':x.r.pos||''},'sl-mini')}<a class="ec-link" href="${esc(x.r.link)}">${esc(x.r.name)}</a></span><div class="ss-team">${esc(x.r.team)}${x.r.comp!=='hbl'?' · '+({cl:'CL',el:'EL',hbl2:'2. HBL'})[x.r.comp]:''} · ${({LW:'LA',LB:'RL',CB:'RM',RB:'RR',RW:'RA',P:'KM',G:'TW'})[x.r.keeper?'G':x.r.pos]||''}</div><div class="sim-mixs">${x.r.keeper?'':esc(mixTxt(x.r))}</div><div class="sim-acts">${cmp(x)}<a class="btn light small" href="#aehnlich?k=${encodeURIComponent(x.r.comp+'|'+x.r.id)}">≈ Ähnliche zu ihm</a></div></td><td class="num"><b class="sim-val" style="--s:${x.sim}%">${x.sim} %</b></td><td class="num">${x.r.age??'–'}</td><td class="num">${chip(x.r,'perfAdj')}</td></tr>`).join('')}
 </tbody></table>${all.length?'':'<div class="empty">Keine passenden Spieler. Filter lockern.</div>'}</div></section>
 <p class="ss-note">Vergleichswerte auf HBL-Niveau umgerechnet (siehe Spielersuche, „Wie wird gerechnet?“). Nur Spieler mit mind. 3 Einsätzen bzw. 120 Minuten. Laufende Saison.</p>`;
 const m=$('#main');m.querySelectorAll('[data-simc]').forEach(e=>e.onchange=()=>{sim.comps[e.dataset.simc]=e.checked;renderSimilar()});
 m.querySelector('[data-sima]').onchange=e=>{sim.maxAge=e.target.value;renderSimilar()};m.querySelector('[data-simo]').onchange=e=>{sim.other=e.target.checked;renderSimilar()}}

let GL=null;const gst={q:'',cat:''};
async function renderGlossary(){if(!GL){$('#main').innerHTML='<div class="loading"><span class="spinner"></span>Glossar wird geladen …</div>';GL=await j('data/glossary.json')}
 if(!GL){$('#main').innerHTML='<section class="card"><div class="empty">Das Glossar konnte nicht geladen werden.</div></section>';return}
 const cats=[...new Set(GL.begriffe.map(b=>b.kategorie))];const q=norm(gst.q);
 const hit=b=>(!gst.cat||b.kategorie===gst.cat)&&(!q||norm([b.begriff,...b.synonyme,b.definition,...b.app.map(a=>a.bezug)].join(' ')).includes(q));
 const list=GL.begriffe.filter(hit);const ART={direkt:'direkt aus den Daten',berechnet:'berechnet',indiz:'Indiz'};
 const src=b=>b.quelle.startsWith('Regel')?`<span class="gl-src gl-rule">${esc(b.quelle)}</span>`:b.quelle.startsWith('Fachsprache')?'<span class="gl-src gl-check">Fachsprache · Definition prüfen</span>':`<span class="gl-src">${esc(b.quelle)}</span>`;
 const card=b=>`<article class="gl-item" id="gl-${esc(norm(b.begriff).replace(/[^a-z0-9]+/g,'-'))}"><div class="gl-head"><h3>${esc(b.begriff)}</h3>${src(b)}</div>${b.synonyme.length?`<div class="gl-syn">auch: ${esc(b.synonyme.join(', '))}</div>`:''}<p>${esc(b.definition)}</p>${b.app.length?`<div class="gl-app"><span>In 7Scouting</span>${b.app.map(a=>`<em class="gl-art-${a.art}" title="${esc(ART[a.art]||a.art)}">${esc(a.bezug)}</em>`).join('')}</div>`:''}</article>`;
 $('#main').innerHTML=`<div class="page-head"><div><div class="eyebrow">WISSEN · HANDBALL</div><h1>Glossar</h1><p>${GL.begriffe.length} Begriffe aus Spiel, Taktik, Training und den Kennzahlen dieser Seite, mit Definition, Quelle und Bezug zu den Werten in der App.</p></div></div>
 <section class="card ss-bar"><div class="ss-barrow"><input type="search" data-gq value="${esc(gst.q)}" placeholder="Begriff suchen, z. B. Gegenstoß, 5:1, Sperre …" aria-label="Begriff suchen"></div>
 <div class="ss-chips">${[['','Alle'],...cats.map(c=>[c,c])].map(([v,l])=>`<button type="button" class="ss-fchip gl-cat${gst.cat===v?' on':''}" data-gcat="${esc(v)}" aria-pressed="${gst.cat===v}">${esc(l)}${v?` <small>${GL.begriffe.filter(b=>b.kategorie===v).length}</small>`:''}</button>`).join('')}</div></section>
 ${cats.filter(c=>list.some(b=>b.kategorie===c)).map(c=>`<section class="gl-sec"><h2>${esc(c)} <small>${list.filter(b=>b.kategorie===c).length}</small></h2><div class="gl-grid">${list.filter(b=>b.kategorie===c).map(card).join('')}</div></section>`).join('')||'<section class="card"><div class="empty">Kein Begriff gefunden. Andere Schreibweise oder Kategorie „Alle“ versuchen.</div></section>'}
 <p class="ss-note gl-foot">${esc(GL.meta.hinweis)} ${esc(GL.meta.zeitfenster||'')}</p>`;
 const m=$('#main'),inp=m.querySelector('[data-gq]');inp.addEventListener('input',()=>{gst.q=inp.value;const p=inp.selectionStart;renderGlossary().then(()=>{const n=$('#main').querySelector('[data-gq]');n.focus();try{n.setSelectionRange(p,p)}catch(e){}})});
 m.querySelectorAll('[data-gcat]').forEach(b=>b.onclick=()=>{gst.cat=b.dataset.gcat;renderGlossary()})}

let slMsg='';
const SLM={field:['perf','perfAdj','potential','goals','quote','posQuote','assists','crunch','xgDiff'],keeper:['perf','perfAdj','potential','svq','prev','saves']};
const POSORDER=['G','LW','LB','CB','RB','RW','P',''];
function renderShortlist(){const items=slList();const byKey=new Map(ALL.map(r=>[r.comp+'|'+r.id,r]));
 const groups=POSORDER.map(ps=>[ps,items.filter(e=>(e.pos||'')===ps||(ps===''&&!POSORDER.includes(e.pos||'')))]).filter(([,l])=>l.length);
 const card=e=>{const r=byKey.get(e.comp+'|'+e.id),keeper=(e.pos==='G')||r?.keeper,ms=SLM[keeper?'keeper':'field'];
  const link=r?.link||(e.comp==='cl'||e.comp==='el'?`./?league=ec#${e.comp}/player/${encodeURIComponent(e.id)}`:`./${e.comp==='hbl2'?'?league=hbl2':''}#player/${e.id}`);
  return `<article class="sl-card"><div class="sl-head">${r?.photo?`<img class="sl-photo" src="${esc(r.photo)}" alt="" loading="lazy" onerror="this.remove()">`:'<div class="sl-photo sl-nophoto"></div>'}<div class="sl-id"><a class="ec-link" href="${esc(link)}"><b>${esc(r?.name||e.name)}</b></a>${statusHTML(r?.status||[],esc,true)}<div class="ss-team">${r?.logo?`<img class="ec-crest" src="${esc(r.logo)}" alt="" loading="lazy" onerror="this.remove()">`:''}${esc(r?.team||e.team||'')}</div>
   <div class="sl-meta">${esc(COMPS[e.comp]||e.comp)} · ${esc(POS[e.pos]||'Position offen')}${r?.age!=null?' · '+r.age+' J.':''}${r?.height?' · '+r.height+' cm':''}${r?' · '+r.games+' Sp.':''}${r?.contract?' · <span class="ec-hbl">Vertrag bis 2027</span>':''}</div></div>
   <div class="sl-actions"><button type="button" class="sl-icon" data-slmove="-1" data-k="${esc(e.comp)}|${esc(e.id)}" title="Nach oben">↑</button><button type="button" class="sl-icon" data-slmove="1" data-k="${esc(e.comp)}|${esc(e.id)}" title="Nach unten">↓</button><button type="button" class="sl-icon sl-del" data-sldel="${esc(e.comp)}|${esc(e.id)}" title="Entfernen">✕</button></div></div>
   ${r?`<div class="sl-vals">${ms.map(k=>{const m=METRICS.find(x=>x[0]===k);return `<div><span>${esc(m[1].replace(/ \(.*\)$/,'').replace('Wurfquote positionsspezifische Zone','Positionsquote').replace('Leistungswert','Ø HPI / 7S').replace('Leistung bereinigt','Bereinigt').replace('Potenzial','Potenzial').replace('Abschlussqualität: Tore − xG','Tore − xG'))}</span>${chip(r,k)}</div>`}).join('')}<div class="sl-basis">${st.hbl?'Auf HBL-Niveau umgerechnet, pro Spiel, Rang gegen die HBL':'Basis: '+(r.basis==='Spiel'?'pro Spiel':'pro 60 Min.')+', Rang im eigenen Wettbewerb'}</div></div>`:'<p class="ss-note">Für diesen Spieler liegen aktuell keine Saisonwerte vor.</p>'}
   <label class="sl-note"><span>Notiz</span><textarea rows="2" data-slnote="${esc(e.comp)}|${esc(e.id)}" placeholder="z. B. Vertrag prüfen, Video ansehen …">${esc(e.note||'')}</textarea></label>
   <div class="sl-added">Gemerkt am ${e.added?new Date(e.added+'T12:00:00').toLocaleDateString('de-DE'):'–'}</div></article>`};
 $('#main').innerHTML=`<div class="page-head"><div><div class="eyebrow">SPIELERSUCHE · ALLE WETTBEWERBE</div><h1>Shortlist</h1><p>Gemerkte Spieler aus Opel HBL, 2. HBL, Champions League und European League mit aktuellen Werten. Merken über den Stern auf jeder Spielerseite und in der Suche.</p></div></div>
 ${slMsg?`<div class="notice">${slMsg}</div>`:''}
 <section class="card sl-tools"><div><b>${items.length} Spieler gemerkt</b><p class="ss-note">Die Shortlist liegt in diesem Browser. Für ein anderes Gerät den Link kopieren und dort öffnen, die Spieler werden dann ergänzt.</p></div><div class="sl-btns"><button type="button" class="btn light small" data-slcopy ${items.length?'':'disabled'}>Link zum Übertragen kopieren</button><a class="btn light small" href="#suche">Zur Spielersuche</a></div><input class="sl-linkfield" readonly hidden></section>
 ${items.length?groups.map(([ps,l])=>`<section class="sl-group"><h2>${esc(POS[ps]||'Ohne Position')} <small>${l.length}</small></h2><div class="sl-grid">${l.map(card).join('')}</div></section>`).join(''):`<section class="card"><div class="empty">Noch keine Spieler auf der Shortlist. In der <a href="#suche">Spielersuche</a> oder auf einer Spielerseite auf ☆ tippen.</div></section>`}
 <div class="ss-legend">${TIERS.map(([l,c])=>`<span><i style="background:${c}"></i>${l}</span>`).join('')}<span><i style="background:#9a9a9a"></i>nicht bewertbar</span></div>`;
 slMsg='';const m=$('#main');
 m.querySelectorAll('[data-slnote]').forEach(el=>el.addEventListener('change',()=>{const [c,...i]=el.dataset.slnote.split('|');slUpdate(c,i.join('|'),{note:el.value})}));
 m.querySelectorAll('[data-sldel]').forEach(el=>el.onclick=()=>{const [c,...i]=el.dataset.sldel.split('|');slRemove(c,i.join('|'))});
 m.querySelectorAll('[data-slmove]').forEach(el=>el.onclick=()=>{const [c,...i]=el.dataset.k.split('|');slMove(c,i.join('|'),+el.dataset.slmove)});
 const cp=m.querySelector('[data-slcopy]');if(cp)cp.onclick=async()=>{const u=exportLink(),f=m.querySelector('.sl-linkfield');try{await navigator.clipboard.writeText(u);cp.textContent='Link kopiert ✓'}catch(e){f.hidden=false;f.value=u;f.select();cp.textContent='Link unten markieren und kopieren'}}}
function route(){const h=location.hash;
 if(h.startsWith('#aehnlich')){if(!st.hbl){st.hbl=true;applyMode()}setNav('suche');$('#league-switch').value='scout';$('#crumb').textContent='Ähnliche Spieler';document.title='Ähnliche Spieler · 7Scouting';renderSimilar();window.scrollTo(0,0);return}
 if(h.startsWith('#glossar')){setNav('glossar');$('#league-switch').value='scout';$('#crumb').textContent='Glossar';document.title='Glossar · 7Scouting';const b=new URLSearchParams(h.split('?')[1]||'').get('b');if(b){gst.q=b;gst.cat=''}window.scrollTo(0,0);renderGlossary().then(()=>{if(!b||!GL)return;const t=norm(b),e=GL.begriffe.find(x=>norm(x.begriff)===t)||GL.begriffe.find(x=>x.synonyme.some(y=>norm(y)===t));const el=e&&document.getElementById('gl-'+norm(e.begriff).replace(/[^a-z0-9]+/g,'-'));if(el){el.classList.add('gl-hit');el.scrollIntoView({block:'center'})}});return}
 if(h.startsWith('#shortlist')){const q=h.split('?import=')[1];if(q){const n=importFrom(q);slMsg=n<0?'Der Link konnte nicht gelesen werden.':n?`${n} Spieler übernommen.`:'Alle Spieler aus dem Link waren schon auf der Shortlist.';history.replaceState(null,'',location.pathname+location.search+'#shortlist')}
  setNav('shortlist');$('#league-switch').value='shortlist';$('#crumb').textContent='Shortlist';document.title='Shortlist · 7Scouting';renderShortlist()}
 else{setNav('suche');$('#league-switch').value='scout';$('#crumb').textContent='Alle Wettbewerbe';document.title='Spielersuche · 7Scouting';render()}window.scrollTo(0,0)}
function setNav(cur){$('#nav').innerHTML=`<a href="#suche" class="${cur==='suche'?'active':''}">Spielersuche</a><a href="#shortlist" class="${cur==='shortlist'?'active':''}">★ Shortlist</a><a href="#glossar" class="${cur==='glossar'?'active':''}">Glossar</a><a href="./">Opel HBL</a><a href="./?league=hbl2">2. HBL</a><a href="./?league=ec#cl/overview">Champions League</a><a href="./?league=ec#el/overview">European League</a>`;
 renderSiteNavigation($('#quick-nav'),cur,icon)}
export async function startScout(){const css=document.createElement('link');css.rel='stylesheet';css.href='ec.css';document.head.append(css);
 $('#league-switch').value='scout';$('#league-label').textContent='SPIELERSUCHE';$('#league-crumb').textContent='SPIELERSUCHE';$('#crumb').textContent='Alle Wettbewerbe';$('#refresh-data')?.setAttribute('hidden','');
 $('#main').innerHTML='<div class="loading"><span class="spinner"></span>Spieler werden geladen …</div>';
 const [m,xg,bios,ctr,cl,el,m2,xg2,bios2,adj,sq]=await Promise.all(['data/main.json','data/xg.json','data/player-bios.json','data/contracts-2027.json','data/ec/cl.json','data/ec/el.json','data/hbl2/main.json','data/hbl2/xg.json','data/hbl2/player-bios.json','data/adjust.json','data/squad.json'].map(j));if(adj)ADJ=adj;if(m){applyRosterRoles(m);m.squad=sq}
 loadSt();ALL=rank(adjust([...(m?hblRows(m,xg,bios,ctr):[]),...(cl?ecRows(cl,'cl'):[]),...(el?ecRows(el,'el'):[]),...(m2?hblRows(m2,xg2,bios2,null,'hbl2'):[])]));for(const r of ALL){r.vOwn=r.v;r.pOwn=r.p}hblScale(ALL);applyMode();
 window.addEventListener('hashchange',route);window.addEventListener('shortlist-change',()=>{if(location.hash.startsWith('#shortlist')){const a=document.activeElement;if(!(a&&a.dataset&&a.dataset.slnote))renderShortlist()}});route()}
