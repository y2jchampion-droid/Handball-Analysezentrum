// Erweiterte Spielersuche über alle Wettbewerbe (Opel HBL, Champions League, European League, später 2. HBL)
// Stufen je Kennzahl: Perzentil gegen dieselbe Position im selben Wettbewerb (Elite ≥ 90, Überdurchschnittlich ≥ 65,
// Durchschnitt ≥ 35, Unterdurchschnittlich ≥ 10, Schlecht < 10), wie in den Radaren.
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

let ALL=null;const st={pos:'',comps:{hbl:true,cl:true,el:true,hbl2:true},talent:false,talentMax:23,tall:false,tallMin:190,contract:false,minGames:3,q:'',crit:{},sort:'perf'};
async function j(u){try{const r=await fetch(u,{cache:'no-store'});return r.ok?await r.json():null}catch(e){return null}}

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
   games:s.games||0,minutes:mn,eligible:noMin?gm>=3:mn>=120,basis:noMin?'Spiel':'60 Min.',contract:ctr.has(r.team+'|'+norm(last)),link:`./${comp==='hbl2'?'?league=hbl2':''}#player/${r.player}`,
   v:{perf:h?.index?.avg??null,goals:per(s.goalsScored),goalsTot:s.goalsScored??null,quote:(s.shots||0)>=5?s.shootingAccuracy:null,posQuote:pq??null,assists:per(s.assists),crunch:c&&c.matchdays>=3?c.avg:null,
    xgDiff:x?per(x.diff):null,m7q:(s.sevenMetreGoalsScored||0)>=2?s.sevenMetreShootingAccuracy??null:null,fb:per(s.fastBreakGoalsScored),steals:per(s.steals),blocks:per(s.blocks),tf:per(s.technicalFaults),susp:per(s.twoMinuteSuspensions),
    svq:keeper?s.goalKeeperSaveAccuracy:null,prev:keeper&&k?per(k.prevented):null,saves:keeper?per(s.goalKeeperShotsSaved):null}})}
 return out}
function ecRows(d,key){
 const T=Object.fromEntries(d.teams.map(t=>[t.id,t]));const out=[];
 for(const p of d.players){const t=T[p.team];if(!t)continue;const s=p.stats||{},g=p.games||1,k=p.k||{},keeper=!!p.keeper,km=p.kMin||0;
  const ps=p.pos||(keeper?'G':null),ty=p.types||{},q=(a)=>a&&a[0]>=3?100*a[1]/a[0]:null;
  const pqA=ps==='LW'||ps==='RW'?ty.wing:ps==='P'?[(ty.pivot?.[0]||0)+(ty.pivotPos?.[0]||0),(ty.pivot?.[1]||0)+(ty.pivotPos?.[1]||0)]:['LB','CB','RB'].includes(ps)?ty.back:null;
  const per=v=>v==null?null:v/g,p60=v=>v==null||km<=0?null:60*v/km;const shots=s.shots||0,goals=s.goals_scored||0,m7s=ty.sevenMetre;
  out.push({comp:key,id:p.id,name:String(p.name).includes(',')?p.name.split(', ').reverse().join(' '):p.name,team:t.ehfName||t.name,logo:t.hbl?`assets/crests/${t.hbl}.png`:t.logo||null,photo:p.photo||null,pos:ps,keeper,age:age(p.dob),height:p.height||null,nat:land(p.cc)||p.nat,
   games:p.games,minutes:keeper?km:null,eligible:keeper?km>=120:p.games>=3,basis:keeper?'60 Min.':'Spiel',contract:false,link:`./?league=ec#${key}/player/${encodeURIComponent(p.id)}`,
   v:{perf:p.s7,goals:keeper?null:per(goals),goalsTot:keeper?null:goals,quote:shots>=5?100*goals/shots:null,posQuote:q(pqA),assists:keeper?null:per(s.assists||0),crunch:null,
    xgDiff:shots?per(goals-(p.xg||0)):null,m7q:q(m7s),fb:per(ty.fastBreak?.[1]||0),steals:per(s.steals||0),blocks:per(s.blocks||0),tf:keeper?p60(s.technical_fouls||0):per(s.technical_fouls||0),susp:per(s.suspensions||0),
    svq:keeper&&(k.paraden+k.gegentore)>0?100*k.paraden/(k.paraden+k.gegentore):null,prev:keeper?p60(k.verhindert):null,saves:keeper?p60(k.paraden):null}})}
 return out}
const HBLSCALE=new Set(['perfAdj','potential']);let ADJ={offset:{hbl:0,cl:0,el:1,hbl2:3.9},growthPerYear:.8,peakAge:25};
function adjust(rows){for(const r of rows){const p=r.v.perf;if(p==null){r.v.perfAdj=null;r.v.potential=null;continue}const a=p-(ADJ.offset[r.comp]||0);r.v.perfAdj=a;r.v.potential=r.age!=null?a+ADJ.growthPerYear*Math.max(0,ADJ.peakAge-r.age):null}return rows}
function rank(rows){ // Perzentile je Wettbewerb + Position (Torhüter getrennt); bereinigte Werte gegen die HBL derselben Position
 const groups={};for(const r of rows)(groups[r.comp+'|'+(r.keeper?'G':r.pos||'?')]=groups[r.comp+'|'+(r.keeper?'G':r.pos||'?')]||[]).push(r);
 const hblPool={};for(const r of rows)if(r.comp==='hbl'&&r.eligible&&r.v.perf!=null)(hblPool[r.keeper?'G':r.pos||'?']=hblPool[r.keeper?'G':r.pos||'?']||[]).push(r.v.perf);
 for(const g of Object.values(groups)){const el=g.filter(r=>r.eligible);const pk=g[0]?(g[0].keeper?'G':g[0].pos||'?'):'?';for(const [k,,,dir] of METRICS){const vals=HBLSCALE.has(k)?(hblPool[pk]||[]):el.map(r=>r.v[k]).filter(v=>v!=null&&Number.isFinite(v));
  for(const r of g){const v=r.v[k];r.p=r.p||{};if(!r.eligible||v==null||!Number.isFinite(v)||vals.length<5){r.p[k]=null;continue}let lo=0,eq=0;for(const x of vals){if(Math.abs(x-v)<1e-9)eq++;else if((v-x)*dir>0)lo++}r.p[k]=100*(lo+.5*eq)/vals.length}}}
 return rows}

function filtered(){const act=Object.entries(st.crit).filter(([,c])=>c.on);return ALL.filter(r=>st.comps[r.comp]).filter(r=>st.pos==='FIELD'?!r.keeper:st.pos?r.pos===st.pos||(st.pos==='G'&&r.keeper):true)
 .filter(r=>r.games>=st.minGames).filter(r=>!st.q||norm(r.name).includes(norm(st.q))).filter(r=>!st.talent||r.age!=null&&r.age<=st.talentMax).filter(r=>!st.tall||r.height!=null&&r.height>=st.tallMin).filter(r=>!st.contract||r.contract)
 .filter(r=>act.every(([k,c])=>{const t=tierOf(r.p?.[k]);return t!=null&&t>=c.from&&t<=c.to}))}
const chip=(r,k)=>{const m=METRICS.find(x=>x[0]===k),v=r.v[k],t=tierOf(r.p?.[k]);if(v==null)return '<span class="ss-na">–</span>';return `<span class="ss-chip" style="--c:${t==null?'#9a9a9a':TIERS[t][1]}" title="${t==null?'nicht bewertbar':TIERS[t][0]+' · P'+Math.round(r.p[k])}">${m[4](v)}</span>`};
function render(){const res=filtered(),act=Object.entries(st.crit).filter(([,c])=>c.on).map(([k])=>k);const cols=[...new Set(['perf','perfAdj','potential',...act])];
 const keeperMode=st.pos==='G';const showM=METRICS.filter(m=>m[2]==='both'||(keeperMode?m[2]==='keeper':m[2]==='field'||!st.pos));
 const sel=(name,val,opts)=>`<select data-s="${name}">${opts.map(([v,l])=>`<option value="${v}" ${String(v)===String(val)?'selected':''}>${l}</option>`).join('')}</select>`;
 const tierOpts=TIERS.map((t,i)=>[i,t[0]]);
 const sorted=res.slice().sort((a,b)=>(b.v[st.sort]??-1e9)*(METRICS.find(m=>m[0]===st.sort)?.[3]||1)-(a.v[st.sort]??-1e9)*(METRICS.find(m=>m[0]===st.sort)?.[3]||1));
 $('#main').innerHTML=`<div class="page-head"><div><div class="eyebrow">SPIELERSUCHE · ALLE WETTBEWERBE</div><h1>Erweiterte Spielersuche</h1><p>Position wählen, Kriterien ankreuzen und die gewünschte Stufe festlegen. Nicht angekreuzte Kriterien gelten nicht.</p></div></div>
 <section class="card ss-form"><div class="ss-top">
  <label>Position ${sel('pos',st.pos,[['','Alle'],['FIELD','Alle Feldspieler'],...Object.entries(POS)])}</label>
  <label>Name <input type="search" data-s="q" value="${esc(st.q)}" placeholder="optional"></label>
  <label>Mind. Einsätze ${sel('minGames',st.minGames,[1,2,3,4,6,8,10].map(n=>[n,n]))}</label>
  <div class="ss-comps">${Object.entries(COMPS).filter(([k])=>ALL.some(r=>r.comp===k)).map(([k,l])=>`<label class="ss-cb"><input type="checkbox" data-comp="${k}" ${st.comps[k]?'checked':''}> ${l}</label>`).join('')}</div></div>
  <div class="ss-crit">
   <div class="ss-row"><label class="ss-cb"><input type="checkbox" data-s="talent" ${st.talent?'checked':''}> Talent</label><span>höchstens <input type="number" data-s="talentMax" value="${st.talentMax}" min="16" max="40"> Jahre</span></div>
   <div class="ss-row"><label class="ss-cb"><input type="checkbox" data-s="tall" ${st.tall?'checked':''}> Groß</label><span>mindestens <input type="number" data-s="tallMin" value="${st.tallMin}" min="160" max="220"> cm</span></div>
   <div class="ss-row"><label class="ss-cb"><input type="checkbox" data-s="contract" ${st.contract?'checked':''}> Vertrag läuft 2027 aus</label><span class="ss-note">nur 1. HBL, Liste von handball-world</span></div>
   ${showM.map(([k,l])=>{const c=st.crit[k]||{on:false,from:2,to:4};return `<div class="ss-row"><label class="ss-cb"><input type="checkbox" data-crit="${k}" ${c.on?'checked':''}> ${l}</label><span>von ${`<select data-from="${k}">${tierOpts.map(([i,t])=>`<option value="${i}" ${c.from==i?'selected':''}>${t}</option>`).join('')}</select>`} bis ${`<select data-to="${k}">${tierOpts.map(([i,t])=>`<option value="${i}" ${c.to==i?'selected':''}>${t}</option>`).join('')}</select>`}</span></div>`}).join('')}
  </div>
  <p class="ss-note"><b>Bereinigung:</b> Leistung bereinigt = Leistungswert minus Wettbewerbsabzug (HBL und CL 0, European League ${nf(ADJ.offset.el)}, 2. HBL ${nf(ADJ.offset.hbl2)}). Potenzial = bereinigter Wert plus ${nf(ADJ.growthPerYear)} pro Jahr bis ${ADJ.peakAge} Jahre. Beide Werte werden gegen die HBL auf derselben Position eingestuft. Grundlage: HBL-Spieler im Europapokal, Wechsler zwischen HBL und 2. HBL, Saisonverläufe seit 2018.</p>
  <p class="ss-note">Stufen: Perzentilrang gegen dieselbe Position im selben Wettbewerb (Elite ab 90, überdurchschnittlich ab 65, Durchschnitt ab 35, unterdurchschnittlich ab 10). HBL pro 60 Minuten, 2. HBL und Europapokal pro Spiel (dort keine Spielzeit) (Torhüter pro 60 Minuten). Bewertet ab 120 Minuten bzw. 3 Einsätzen. Ist ein Kriterium angekreuzt und hat ein Spieler dafür keinen Wert (z. B. Crunch Time im Europapokal), fällt er heraus.</p>
  <button type="button" class="btn light small" data-reset>Alles zurücksetzen</button></section>
 <section class="card"><div class="card-head"><div><h2>${res.length} Spieler gefunden</h2><p>Sortiert nach ${esc(METRICS.find(m=>m[0]===st.sort)?.[1]||'')} · Klick auf eine Spalte sortiert</p></div></div><div class="table-scroll"><table class="ec-table ss-table"><thead><tr><th>Spieler</th><th>Wettbewerb</th><th>Pos.</th><th class="num">Alter</th><th class="num">Größe</th><th class="num">Sp</th>${cols.map(k=>`<th class="num ${st.sort===k?'sorted':''}" data-sort="${k}">${esc(METRICS.find(m=>m[0]===k)[1].replace(/ \(.*\)$/,''))}</th>`).join('')}</tr></thead><tbody>
 ${sorted.slice(0,300).map(r=>`<tr><td><span class="ss-namecell">${starButton({comp:r.comp,id:r.id,name:r.name,team:r.team,pos:r.keeper?'G':r.pos||''},'sl-mini')}<a class="ec-link" href="${esc(r.link)}">${r.photo?`<img class="ec-thumb" src="${esc(r.photo)}" alt="" loading="lazy">`:''}${esc(r.name)}</a></span><div class="ss-team">${r.logo?`<img class="ec-crest" src="${esc(r.logo)}" alt="" loading="lazy" onerror="this.remove()">`:''}${esc(r.team)}${r.contract?' <span class="ec-hbl">2027</span>':''}</div></td><td>${COMPS[r.comp]}</td><td>${esc(POS[r.pos]||'–')}</td><td class="num">${r.age??'–'}</td><td class="num">${r.height?r.height+' cm':'–'}</td><td class="num">${r.games}</td>${cols.map(k=>`<td class="num">${chip(r,k)}</td>`).join('')}</tr>`).join('')}
 </tbody></table>${res.length?'':'<div class="empty">Kein Spieler erfüllt alle Kriterien. Kriterien lockern oder Stufen erweitern.</div>'}${res.length>300?'<div class="empty">Die ersten 300 Treffer werden angezeigt.</div>':''}</div></section>
 <div class="ss-legend">${TIERS.map(([l,c])=>`<span><i style="background:${c}"></i>${l}</span>`).join('')}<span><i style="background:#9a9a9a"></i>nicht bewertbar</span></div>`;
 bind()}
function bind(){const m=$('#main');
 m.querySelectorAll('[data-s]').forEach(el=>el.addEventListener('change',()=>{const k=el.dataset.s;st[k]=el.type==='checkbox'?el.checked:el.type==='number'||k==='minGames'?+el.value:el.value;render()}));
 m.querySelectorAll('[data-comp]').forEach(el=>el.onchange=()=>{st.comps[el.dataset.comp]=el.checked;render()});
 m.querySelectorAll('[data-crit]').forEach(el=>el.onchange=()=>{const k=el.dataset.crit;st.crit[k]={...(st.crit[k]||{from:2,to:4}),on:el.checked};render()});
 m.querySelectorAll('[data-from],[data-to]').forEach(el=>el.onchange=()=>{const k=el.dataset.from||el.dataset.to,c=st.crit[k]||{on:true,from:2,to:4};c[el.dataset.from?'from':'to']=+el.value;c.on=true;if(c.from>c.to)[c.from,c.to]=[c.to,c.from];st.crit[k]=c;render()});
 m.querySelectorAll('[data-sort]').forEach(th=>th.onclick=()=>{st.sort=th.dataset.sort;render()});
 m.querySelector('[data-reset]').onclick=()=>{Object.assign(st,{pos:'',talent:false,tall:false,contract:false,minGames:3,q:'',crit:{},sort:'perf'});render()}}

let slMsg='';
const SLM={field:['perf','perfAdj','potential','goals','quote','posQuote','assists','crunch','xgDiff'],keeper:['perf','perfAdj','potential','svq','prev','saves']};
const POSORDER=['G','LW','LB','CB','RB','RW','P',''];
function renderShortlist(){const items=slList();const byKey=new Map(ALL.map(r=>[r.comp+'|'+r.id,r]));
 const groups=POSORDER.map(ps=>[ps,items.filter(e=>(e.pos||'')===ps||(ps===''&&!POSORDER.includes(e.pos||'')))]).filter(([,l])=>l.length);
 const card=e=>{const r=byKey.get(e.comp+'|'+e.id),keeper=(e.pos==='G')||r?.keeper,ms=SLM[keeper?'keeper':'field'];
  const link=r?.link||(e.comp==='cl'||e.comp==='el'?`./?league=ec#${e.comp}/player/${encodeURIComponent(e.id)}`:`./${e.comp==='hbl2'?'?league=hbl2':''}#player/${e.id}`);
  return `<article class="sl-card"><div class="sl-head">${r?.photo?`<img class="sl-photo" src="${esc(r.photo)}" alt="" loading="lazy" onerror="this.remove()">`:'<div class="sl-photo sl-nophoto"></div>'}<div class="sl-id"><a class="ec-link" href="${esc(link)}"><b>${esc(r?.name||e.name)}</b></a><div class="ss-team">${r?.logo?`<img class="ec-crest" src="${esc(r.logo)}" alt="" loading="lazy" onerror="this.remove()">`:''}${esc(r?.team||e.team||'')}</div>
   <div class="sl-meta">${esc(COMPS[e.comp]||e.comp)} · ${esc(POS[e.pos]||'Position offen')}${r?.age!=null?' · '+r.age+' J.':''}${r?.height?' · '+r.height+' cm':''}${r?' · '+r.games+' Sp.':''}${r?.contract?' · <span class="ec-hbl">Vertrag bis 2027</span>':''}</div></div>
   <div class="sl-actions"><button type="button" class="sl-icon" data-slmove="-1" data-k="${esc(e.comp)}|${esc(e.id)}" title="Nach oben">↑</button><button type="button" class="sl-icon" data-slmove="1" data-k="${esc(e.comp)}|${esc(e.id)}" title="Nach unten">↓</button><button type="button" class="sl-icon sl-del" data-sldel="${esc(e.comp)}|${esc(e.id)}" title="Entfernen">✕</button></div></div>
   ${r?`<div class="sl-vals">${ms.map(k=>{const m=METRICS.find(x=>x[0]===k);return `<div><span>${esc(m[1].replace(/ \(.*\)$/,'').replace('Wurfquote positionsspezifische Zone','Positionsquote').replace('Leistungswert','Ø HPI / 7S').replace('Leistung bereinigt','Bereinigt').replace('Potenzial','Potenzial').replace('Abschlussqualität: Tore − xG','Tore − xG'))}</span>${chip(r,k)}</div>`}).join('')}<div class="sl-basis">Basis: ${r.basis==='Spiel'?'pro Spiel':'pro 60 Min.'}</div></div>`:'<p class="ss-note">Für diesen Spieler liegen aktuell keine Saisonwerte vor.</p>'}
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
 if(h.startsWith('#shortlist')){const q=h.split('?import=')[1];if(q){const n=importFrom(q);slMsg=n<0?'Der Link konnte nicht gelesen werden.':n?`${n} Spieler übernommen.`:'Alle Spieler aus dem Link waren schon auf der Shortlist.';history.replaceState(null,'',location.pathname+location.search+'#shortlist')}
  setNav('shortlist');$('#league-switch').value='shortlist';$('#crumb').textContent='Shortlist';document.title='Shortlist · 7Scouting';renderShortlist()}
 else{setNav('suche');$('#league-switch').value='scout';$('#crumb').textContent='Alle Wettbewerbe';document.title='Spielersuche · 7Scouting';render()}window.scrollTo(0,0)}
function setNav(cur){$('#nav').innerHTML=`<a href="#suche" class="${cur==='suche'?'active':''}">Spielersuche</a><a href="#shortlist" class="${cur==='shortlist'?'active':''}">★ Shortlist</a><a href="./">Opel HBL</a><a href="./?league=hbl2">2. HBL</a><a href="./?league=ec#cl/overview">Champions League</a><a href="./?league=ec#el/overview">European League</a>`;
 const q=$('#quick-nav');if(q)q.innerHTML=`<a class="bottom-tab" href="./"><span>HBL</span></a><a class="bottom-tab" href="./?league=ec#cl/overview"><span>Europa</span></a><a class="bottom-tab" href="#suche" ${cur==='suche'?'aria-current="page"':''}><span>Suche</span></a><a class="bottom-tab" href="#shortlist" ${cur==='shortlist'?'aria-current="page"':''}><span>★ Shortlist</span></a>`}
export async function startScout(){const css=document.createElement('link');css.rel='stylesheet';css.href='ec.css';document.head.append(css);
 $('#league-switch').value='scout';$('#league-label').textContent='SPIELERSUCHE';$('#league-crumb').textContent='SPIELERSUCHE';$('#crumb').textContent='Alle Wettbewerbe';$('#refresh-data')?.setAttribute('hidden','');
 $('#main').innerHTML='<div class="loading"><span class="spinner"></span>Spieler werden geladen …</div>';
 const [m,xg,bios,ctr,cl,el,m2,xg2,bios2,adj]=await Promise.all(['data/main.json','data/xg.json','data/player-bios.json','data/contracts-2027.json','data/ec/cl.json','data/ec/el.json','data/hbl2/main.json','data/hbl2/xg.json','data/hbl2/player-bios.json','data/adjust.json'].map(j));if(adj)ADJ=adj;
 ALL=rank(adjust([...(m?hblRows(m,xg,bios,ctr):[]),...(cl?ecRows(cl,'cl'):[]),...(el?ecRows(el,'el'):[]),...(m2?hblRows(m2,xg2,bios2,null,'hbl2'):[])]));
 window.addEventListener('hashchange',route);window.addEventListener('shortlist-change',()=>{if(location.hash.startsWith('#shortlist')){const a=document.activeElement;if(!(a&&a.dataset&&a.dataset.slnote))renderShortlist()}});route()}
