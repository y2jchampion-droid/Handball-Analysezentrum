import {icon as uiIcon} from './ui-icons.mjs';
// Europapokal (EHF Champions League & European League) · 7Scouting
// Daten: site/data/ec/{cl,el}.json (scripts/ec_data.py, Sportradar). Spielverläufe: data/ec/reports/<id>.json

import {radarSVG} from './player-radar.mjs';
import {midrank,tierFor} from './benchmarks.mjs';
import {starButton} from './shortlist.mjs';
const $=s=>document.querySelector(s);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nf=(v,d=1)=>v==null||!Number.isFinite(+v)?'–':new Intl.NumberFormat('de-DE',{minimumFractionDigits:d,maximumFractionDigits:d}).format(v);
const n0=v=>nf(v,0),f1=v=>nf(v,1),sg=(v,d=1)=>v==null?'–':(v>0.05?'+':v<-0.05?'−':'±')+nf(Math.abs(v),d);
const pct=(a,b)=>b?100*a/b:null;
const date=v=>v?new Date(v).toLocaleString('de-DE',{timeZone:'Europe/Berlin',weekday:'short',day:'2-digit',month:'2-digit',hour:'2-digit',minute:'2-digit'}):'Termin offen';
const POS={G:'Tor',LW:'Linksaußen',RW:'Rechtsaußen',W:'Außen',LB:'Rückraum links',RB:'Rückraum rechts',CB:'Rückraum Mitte',P:'Kreis'};
const COMP={cl:'Champions League',el:'European League'};
const ISO=Object.fromEntries('DEU:DE,FRA:FR,ESP:ES,DNK:DK,SWE:SE,NOR:NO,ISL:IS,HUN:HU,POL:PL,CRO:HR,HRV:HR,SRB:RS,SLO:SI,SVN:SI,MKD:MK,MNE:ME,BIH:BA,POR:PT,PRT:PT,AUT:AT,SUI:CH,CHE:CH,NED:NL,NLD:NL,BEL:BE,CZE:CZ,SVK:SK,ROU:RO,BLR:BY,UKR:UA,RUS:RU,LTU:LT,LVA:LV,LAT:LV,EST:EE,FIN:FI,FAR:FO,FRO:FO,GRE:GR,GRC:GR,TUR:TR,ITA:IT,ISR:IL,EGY:EG,TUN:TN,ALG:DZ,DZA:DZ,MAR:MA,BRA:BR,ARG:AR,CHI:CL,CHL:CL,URU:UY,URY:UY,CUB:CU,USA:US,CAN:CA,JPN:JP,KOR:KR,QAT:QA,IRN:IR,BRN:BH,KSA:SA,SAU:SA,ANG:AO,AGO:AO,CMR:CM,CIV:CI,SEN:SN,GBR:GB,IRL:IE,LUX:LU,GEO:GE,KOS:XK,ALB:AL,BUL:BG,BGR:BG,MDA:MD,CYP:CY,KAZ:KZ,VEN:VE,MEX:MX,DOM:DO,PUR:PR,CPV:CV,GUI:GN,COD:CD,NGR:NG,NGA:NG,AUS:AU,NZL:NZ,CHN:CN,IND:IN'.split(',').map(x=>x.split(':')));let DN=null;try{DN=new Intl.DisplayNames(['de'],{type:'region'})}catch(e){}
const nation=p=>{const c=ISO[p.cc]||ISO[p.nation];try{if(c&&DN)return DN.of(c)}catch(e){}return p.nat||p.nation||null};
const NAV=[['overview','Überblick'],['matches','Spielplan & Ergebnisse'],['standings','Tabellen & K.-o.-Runde'],['teams','Teams'],['players','Feldspieler'],['keepers','Torhüter'],['hbl','HBL-Teams in Europa'],['method','7S-Index & Daten']];
const DATA={};let comp='cl',section='overview',detail='',D=null,T={},PL={};
const st={sort:{},team:'',pos:'',min:3,q:'',table:'total'};

async function data(key){if(!DATA[key]){const r=await fetch('data/ec/'+key+'.json',{cache:'no-cache'});if(!r.ok)throw Error('Europapokal-Daten nicht verfügbar.');DATA[key]=await r.json()}return DATA[key]}
const logoOf=t=>t?.hbl?`assets/crests/${t.hbl}.png`:t?.logo||null;
const crest=(id,tt)=>{const t=tt||T[id],l=logoOf(t);return l?`<img class="ec-crest" src="${esc(l)}" alt="" loading="lazy">`:`<span class="ec-crest ec-ini">${esc((t?.abbr||t?.name||'?').slice(0,3))}</span>`};
const deName=n=>String(n||'').replace(/^(\d)(?:st|nd|rd|th) Ranked Team (?:Main Round, )?Group (\w+)$/,'Gruppe $2, Platz $1').replace(/^Semifinalist (\d)$/,'Halbfinalist $1').replace(/^Quarterfinalist (\d)$/,'Viertelfinalist $1').replace(/^3rd Place Finalist (\d)$/,'HF-Verlierer $1').replace(/^Finalist (\d)$/,'Finalist $1').replace(/^Winner (.*)$/,'Sieger $1');
const tname=id=>deName(T[id]?.name)||'Noch offen';
const tlink=id=>id?`<a class="ec-link" href="#${comp}/team/${encodeURIComponent(id)}">${crest(id)}${esc(tname(id))}${T[id]?.hbl?' <span class="ec-hbl">HBL</span>':''}</a>`:'<span class="ec-muted">noch offen</span>';
const plink=p=>`<a class="ec-link" href="#${comp}/player/${encodeURIComponent(p.id)}">${p.photo?`<img class="ec-thumb" src="${esc(p.photo)}" alt="" loading="lazy">`:''}${esc(p.name)}</a>`;
const ssn=()=>{const m=String(D.season||'').match(/(\d\d)\/(\d\d)/);return m?`20${m[1]}/${m[2]}`:''};
const head=(title,sub,extra='')=>`<div class="page-head"><div><div class="eyebrow">${esc(COMP[comp]).toUpperCase()} · ${ssn()}</div><h1>${title}</h1><p>${sub}</p></div>${extra}</div>`;
const kpi=(label,v,note)=>`<div class="kpi"><div class="kpi-label">${label}</div><div class="kpi-number">${v}</div><div class="kpi-note">${note}</div></div>`;
const card=(title,body,sub='')=>`<section class="card"><div class="card-head"><div><h2>${title}</h2>${sub?`<p>${sub}</p>`:''}</div></div>${body}</section>`;
function table(cols,rows,id,opts={}){ // cols: [key,label,fmt,num]
 const s=st.sort[id]||opts.sort||[cols.find(c=>c[3])?.[0],-1];const [sk,dir]=s;
 const sorted=sk?rows.slice().sort((a,b)=>{const x=a[sk],y=b[sk];if(x==null&&y==null)return 0;if(x==null)return 1;if(y==null)return -1;return (typeof x==='string'?x.localeCompare(y):x-y)*dir}):rows;
 const lim=opts.limit?sorted.slice(0,opts.limit):sorted;
 return `<div class="table-scroll"><table class="ec-table"><thead><tr>${opts.rank?'<th>#</th>':''}${cols.map(([k,l,,num])=>`<th class="${num?'num':''} ${sk===k?'sorted':''}" ${opts.nosort?'':`data-sort="${id}|${k}"`}>${l}${sk===k?(dir<0?' ↓':' ↑'):''}</th>`).join('')}</tr></thead><tbody>${lim.map((r,i)=>`<tr class="${r._hl?'ec-hl':''}">${opts.rank?`<td class="num ec-muted">${i+1}</td>`:''}${cols.map(([k,,f,num])=>`<td class="${num?'num':''}">${f?f(r[k],r):esc(r[k])}</td>`).join('')}</tr>`).join('')}</tbody></table>${lim.length?'':'<div class="empty">Keine passenden Daten.</div>'}</div>`}
const tabs=(name,opts,cur)=>`<div class="ec-tabs">${opts.map(([k,l])=>`<button type="button" class="${k===cur?'active':''}" data-${name}="${k}">${l}</button>`).join('')}</div>`;

// ------------------------------------------------------------------ Ableitungen
function pRow(p){const s=p.stats||{},g=p.games||1,k=p.k||{};const shots=s.shots||0,goals=s.goals_scored||0;
 return {...p,teamName:tname(p.team),posName:POS[p.pos]||'–',goals,shots,quote:pct(goals,shots),fg:s.field_goals||0,m7:s.seven_m_goals||0,ast:s.assists||0,pts:goals+(s.assists||0),
  st:s.steals||0,bl:s.blocks||0,tf:s.technical_fouls||0,su:s.suspensions||0,gpg:goals/g,apg:(s.assists||0)/g,diff:p.xg!=null&&shots?goals-p.xg:null,
  kmin:p.kMin??null,sv:k.paraden??s.saves??0,ga:k.gegentore??null,svq:k.paraden!=null?pct(k.paraden,(k.paraden||0)+(k.gegentore||0)):null,prev:k.verhindert??null,_hl:!!T[p.team]?.hbl}}
function tRow(t){const s=t.stats||{},g=t.games||0;return {...t,g,gf:s.goals_scored||0,ga:s.goals_conceded||0,gpg:g?(s.goals_scored||0)/g:null,gapg:g?(s.goals_conceded||0)/g:null,
 quote:pct(s.goals_scored||0,s.shots||0),svq:pct(s.saves||0,(s.saves||0)+(s.goals_conceded||0)),xgd:g?((t.xg||0)-(t.xga||0))/g:null,xgpg:g?(t.xg||0)/g:null,xgapg:g?(t.xga||0)/g:null,
 kp:g?(t.keeperPrevented||0)/g:null,tf:g?(s.technical_fouls||0)/g:null,stl:g?(s.steals||0)/g:null,h2:g&&t.h2?(t.h2[0]-t.h2[1])/g:null,_hl:!!t.hbl}}
const s7cell=v=>v==null?'–':`<b class="ec-s7" style="--v:${Math.max(0,Math.min(1,(v-55)/30))}">${nf(v)}</b>`;
const quoteCell=v=>v==null?'–':nf(v,1)+' %';

// ------------------------------------------------------------------ Seiten
function overview(){const done=D.matches.filter(m=>m.status==='closed'),next=D.matches.filter(m=>m.status!=='closed'&&m.home&&m.away).slice(0,6);
 const P=D.players.map(pRow),field=P.filter(p=>!p.keeper),keep=P.filter(p=>p.keeper);
 const top=(arr,k,n=5)=>arr.filter(p=>p[k]!=null).sort((a,b)=>b[k]-a[k]).slice(0,n);
 const s7f=top(field.filter(p=>p.s7n>=3),'s7'),s7k=top(keep.filter(p=>p.s7n>=3),'s7',3);
 const mini=(title,rows,val)=>card(title,`<ol class="ec-rank">${rows.map(p=>`<li><span>${plink(p)}<small>${esc(p.teamName)}</small></span><b>${val(p)}</b></li>`).join('')}</ol>`);
 return head(`${COMP[comp]} ${esc(D.season?.replace(/^.*?(\d\d\/\d\d)$/,'20$1')||'')}`,`${done.length} von ${D.matches.length} Spielen gespielt · Daten: Sportradar`)+
 `<div class="kpis">${kpi('Spiele',`${done.length}`,`${D.matches.length-done.length} noch offen`)}${kpi('Tore pro Spiel',nf(done.reduce((s,m)=>s+m.hs+m.as,0)/Math.max(1,done.length)),'beide Teams')}${kpi('Teams',D.teams.length,`${D.teams.filter(t=>t.hbl).length} aus der HBL`)}${kpi('Spieler',P.length,'mit Einsatz')}</div>
 <div class="ec-grid3">${mini('Torjäger',top(field,'goals'),p=>n0(p.goals))}${mini('Assists',top(field,'ast'),p=>n0(p.ast))}${mini('7S-Index · Feld',s7f,p=>nf(p.s7))}</div>
 <div class="ec-grid2">${card('Zuletzt gespielt',done.slice(-6).reverse().map(matchRow).join(''))}${card('Als Nächstes',next.map(matchRow).join('')||'<div class="empty">Keine Termine.</div>')}</div>
 <div class="ec-grid2">${mini('Torhüter · 7S-Index',s7k,p=>nf(p.s7))}${card('HBL-Teams',D.teams.filter(t=>t.hbl).map(tRow).map(t=>`<div class="ec-line">${tlink(t.id)}<span>${t.g?`${n0(t.gf)}:${n0(t.ga)} Tore · xG-Diff. ${sg(t.xgd)}`:'noch kein Spiel'}</span></div>`).join('')||'<div class="empty">Kein HBL-Team.</div>')}</div>`}

function matchRow(m){const done=m.status==='closed';return `<a class="ec-match" href="#${comp}/match/${encodeURIComponent(m.id)}"><small>${esc(stageLabel(m))} · ${date(m.date)}</small><span class="ec-mt">${crest(m.home)}<span>${esc(tname(m.home))}</span></span><b>${done?`${m.hs}:${m.as}`:'–:–'}</b><span class="ec-mt ec-right"><span>${esc(tname(m.away))}</span>${crest(m.away)}</span>${done&&m.h1!=null?`<small class="ec-ht">(${m.h1}:${m.a1})</small>`:''}</a>`}
const RN={quarterfinal:'Viertelfinale',semifinal:'Halbfinale',final:'Finale','3rd_place_final':'Spiel um Platz 3',round_of_16:'Achtelfinale',playoff_round:'Play-off-Runde',round_of_32:'Sechzehntelfinale'};
function stageLabel(m){const gn=String(m.groupName||''),main=/Main Round/i.test(gn);const g=gn?('Gruppe '+gn.replace(/^Main Round,\s*/i,'').replace(/^Group\s*/i,'')):'';const ph=main?'Hauptrunde':{'regular season':'Gruppenphase','playoffs':'K.-o.-Runde','qualification':'Qualifikation'}[m.stage]||m.stage||'';return [ph,g,m.roundName&&m.roundName!=='None'&&!/^\d+$/.test(m.roundName)?(RN[m.roundName]||m.roundName):m.round?`Spieltag ${m.round}`:''].filter(Boolean).join(' · ')}

function matches(){const stages=[...new Set(D.matches.map(m=>m.stage))];const f=st.team;let list=D.matches.filter(m=>!f||m.home===f||m.away===f);
 const by={};for(const m of list){const k=stageLabel({...m,groupName:null,round:m.round,roundName:m.roundName});(by[k]=by[k]||[]).push(m)}
 return head('Spielplan & Ergebnisse','Alle Spiele mit Ergebnis und Halbzeitstand. Klick auf ein Spiel öffnet die Spielseite.')+teamFilter()+Object.entries(by).map(([k,ms])=>card(esc(k),ms.map(matchRow).join(''))).join('')}
function teamFilter(){return `<div class="ec-filters"><label>Team <select data-filter="team"><option value="">Alle Teams</option>${D.teams.slice().sort((a,b)=>a.name.localeCompare(b.name)).map(t=>`<option value="${esc(t.id)}" ${st.team===t.id?'selected':''}>${esc(t.name)}</option>`).join('')}</select></label></div>`}

function standings(){const types=[['total','Gesamt'],['home','Heim'],['away','Auswärts'],['first_half_total','1. Halbzeit'],['second_half_total','2. Halbzeit']].filter(([k])=>D.tables[k]);
 const groups=D.tables[st.table]||D.tables.total||[];
 const cols=[['team','Team',v=>tlink(v)],['p','Sp',n0,1],['w','S',n0,1],['d','U',n0,1],['l','N',n0,1],['goals','Tore',(v,r)=>`${r.gf}:${r.ga}`,1],['diff','Diff.',v=>sg(v,0),1],['pts','Pkt',v=>`<b>${v}</b>`,1]];
 const ko=D.matches.filter(m=>m.stage==='playoffs');const rounds={};for(const m of ko)(rounds[m.roundName||m.round]=rounds[m.roundName||m.round]||[]).push(m);
 return head('Tabellen & K.-o.-Runde','Offizielle Gruppentabellen von Sportradar. HBL-Teams sind hervorgehoben.')+tabs('table',types,st.table)+
 `<div class="ec-grid2">${groups.map(g=>card(esc(/^[A-Z]$/.test(g.name)?'Gruppe '+g.name:String(g.name||'').replace('Main Round, Group','Hauptrunde, Gruppe')),table(cols,g.rows.map(r=>({...r,goals:r.gf-r.ga,_hl:!!T[r.team]?.hbl})),'',{nosort:1,sort:[null]}))).join('')}</div>`+
 (ko.length?card('K.-o.-Runde',`<div class="ec-bracket">${Object.entries(rounds).map(([r,ms])=>`<div class="ec-bcol"><h3>${esc(RN[r]||(/^\d+$/.test(r)?'Runde '+r:r))}</h3>${pairs(ms).map(p=>`<div class="ec-tie">${p.map(m=>`<a href="#${comp}/match/${encodeURIComponent(m.id)}"><span>${crest(m.home)}${esc(tname(m.home))}</span><b>${m.status==='closed'?m.hs+':'+m.as:date(m.date)}</b><span>${esc(tname(m.away))}${crest(m.away)}</span></a>`).join('')}${aggregate(p)}</div>`).join('')}</div>`).join('')}</div>`):'')}
function pairs(ms){const by={};for(const m of ms){const k=[m.home,m.away].sort().join('|');(by[k]=by[k]||[]).push(m)}return Object.values(by)}
function aggregate(p){if(p.length<2||p.some(m=>m.status!=='closed'))return '';const a=p[0].home,b=p[0].away;let ga=0,gb=0;for(const m of p){if(m.home===a){ga+=m.hs;gb+=m.as}else{ga+=m.as;gb+=m.hs}}return `<small class="ec-agg">Gesamt ${esc(tname(a))} ${ga}:${gb}</small>`}

function teams(){const rows=D.teams.filter(t=>t.games).map(tRow);
 const cols=[['name','Team',(v,r)=>tlink(r.id)],['g','Sp',n0,1],['gpg','Tore/Sp',f1,1],['gapg','Gegentore/Sp',f1,1],['quote','Wurfquote',quoteCell,1],['svq','Paradenquote',quoteCell,1],['xgpg','xG/Sp',f1,1],['xgapg','xG gegen/Sp',f1,1],['xgd','xG-Diff./Sp',v=>sg(v),1],['kp','TW verhindert/Sp',v=>sg(v,2),1],['stl','Ballgewinne/Sp',f1,1],['tf','Techn. Fehler/Sp',f1,1],['h2','2. HZ Diff./Sp',v=>sg(v),1]];
 return head('Teams','Alle Teams mit Spielen, pro Spiel. Spalten lassen sich sortieren.')+card('Team-Vergleich',table(cols,rows,'teams',{rank:1,sort:['xgd',-1]}))}

function players(keepers=false){let P=D.players.map(pRow).map(p=>({...p,ga60:p60(p.ga,p),sv60:p60(p.sv,p),prev60:p60(p.prev,p)})).filter(p=>keepers?p.keeper:!p.keeper).filter(p=>p.games>=st.min).filter(p=>!st.team||p.team===st.team).filter(p=>!st.pos||p.pos===st.pos).filter(p=>!st.q||p.name.toLowerCase().includes(st.q.toLowerCase()));
 const cols=keepers?[['name','Spieler',(v,r)=>plink(r)],['teamName','Team',(v,r)=>tlink(r.team)],['games','Sp',n0,1],['s7','7S-Index',s7cell,1],['sv','Paraden',n0,1],['kmin','Minuten',n0,1],['ga','Gegentore',n0,1],['ga60','Gegentore/60',f1,1],['sv60','Paraden/60',f1,1],['svq','Quote',quoteCell,1],['prev','Tore verhindert',v=>sg(v),1],['prev60','verhindert/60',v=>sg(v,2),1],['ast','Assists',n0,1]]
  :[['name','Spieler',(v,r)=>plink(r)],['teamName','Team',(v,r)=>tlink(r.team)],['posName','Pos.'],['games','Sp',n0,1],['s7','7S-Index',s7cell,1],['goals','Tore',n0,1],['shots','Würfe',n0,1],['quote','Quote',quoteCell,1],['m7','7m',n0,1],['ast','Assists',n0,1],['pts','Scorer',n0,1],['gpg','Tore/Sp',f1,1],['xg','xG',f1,1],['diff','Tore−xG',v=>sg(v),1],['st','Ballgew.',n0,1],['bl','Blocks',n0,1],['tf','Techn. F.',n0,1],['su','2 Min',n0,1]];
 const posOpts=['LW','LB','CB','RB','RW','P'];
 return head(keepers?'Torhüter':'Feldspieler',keepers?'Paraden aus den Spielverläufen. „Tore verhindert“: erwartete Gegentore (xG aufs Tor) minus Gegentore.':'Saisonwerte im Wettbewerb. HBL-Spieler sind hervorgehoben.')+
 `<div class="ec-filters"><label>Suche <input type="search" data-filter="q" value="${esc(st.q)}" placeholder="Name"></label><label>Team <select data-filter="team"><option value="">Alle</option>${D.teams.slice().sort((a,b)=>a.name.localeCompare(b.name)).map(t=>`<option value="${esc(t.id)}" ${st.team===t.id?'selected':''}>${esc(t.name)}</option>`).join('')}</select></label>${keepers?'':`<label>Position <select data-filter="pos"><option value="">Alle</option>${posOpts.map(k=>`<option value="${k}" ${st.pos===k?'selected':''}>${POS[k]}</option>`).join('')}</select></label>`}<label>Mind. Spiele <select data-filter="min">${[1,2,3,4,6].map(n=>`<option ${st.min==n?'selected':''}>${n}</option>`).join('')}</select></label></div>`+
 card(`${P.length} Spieler`,table(cols,P,keepers?'keepers':'players',{rank:1,sort:[keepers?'s7':'goals',-1],limit:200}))}

function bar(v,max,cls=''){return `<span class="ec-bar ${cls}"><i style="width:${Math.max(0,Math.min(100,100*Math.abs(v)/max))}%"></i></span>`}
function teamPage(){const t=T[detail];if(!t)return head('Team nicht gefunden','');const r=tRow(t);const ms=D.matches.filter(m=>m.home===t.id||m.away===t.id);
 const P=D.players.filter(p=>p.team===t.id).map(pRow);
 const ph=(t.phases||[]).map((x,i)=>({lab:`${i*10}–${i*10+10}`,d:x[0]-x[1],f:x[0],a:x[1]}));const mx=Math.max(1,...ph.map(x=>Math.abs(x.d)));
 const zones=Object.entries(t.zonesFor||{}).sort((a,b)=>b[1]-a[1]);const zAg=Object.entries(t.zonesAgainst||{}).sort((a,b)=>b[1]-a[1]);
 const TYPES={sevenMetre:'7 m',fastBreak:'Gegenstoß',pivot:'Kreis',breakthrough:'Durchbruch',freeThrow:'Freiwurf',wing:'Außen (ohne Wurfart)',back:'Rückraum (ohne Wurfart)',pivotPos:'Kreisläufer (ohne Wurfart)',other:'ohne Wurfart und Position'};
 const ty=Object.entries(t.types||{}).sort((a,b)=>b[1][0]-a[1][0]);
 return `<a class="back-link" href="#${comp}/teams">← Alle Teams</a>`+head(`${logoOf(t)?`<img class="ec-bigcrest" src="${esc(logoOf(t))}" alt="">`:''}${esc(t.name)}`,`${[t.country||'',''].filter(Boolean).join('')}${t.hbl?`${t.country?' · ':''}HBL: <a href="./#team/${esc(t.hbl)}">${esc(t.hblName||'')}</a>`:''}`)+
 (r.g?`<div class="kpis">${kpi('Tore pro Spiel',nf(r.gpg),`Gegentore ${nf(r.gapg)}`)}${kpi('xG-Differenz/Sp',sg(r.xgd),`xG ${nf(r.xgpg)} · gegen ${nf(r.xgapg)}`)}${kpi('Wurfquote',quoteCell(r.quote),`Paraden ${quoteCell(r.svq)}`)}${kpi('Halbzeiten',`${sg(t.h1?(t.h1[0]-t.h1[1])/r.g:null)} / ${sg(r.h2)}`,'Tordifferenz pro Spiel, 1. / 2. HZ')}</div>
 <div class="ec-grid2">${card('Tordifferenz je 10 Minuten','<div class="ec-phases">'+ph.map(x=>`<div><span>${x.lab}</span>${bar(x.d,mx,x.d>=0?'pos':'neg')}<b>${sg(x.d,0)}</b><small>${x.f}:${x.a}</small></div>`).join('')+'</div>','Summe aller Spiele')}
 ${card('Über- und Unterzahl',`<div class="ec-line"><span>Überzahl (Tore : Gegentore)</span><b>${t.powerplay?.[0]??0}:${t.powerplay?.[1]??0}</b></div><div class="ec-line"><span>Unterzahl (Tore : Gegentore)</span><b>${t.shorthanded?.[0]??0}:${t.shorthanded?.[1]??0}</b></div><div class="ec-line"><span>Torhüter: Tore verhindert</span><b>${sg(t.keeperPrevented)}</b></div>`,'Tore während laufender Zeitstrafen')}</div>
 <div class="ec-grid2">${card('Abschlüsse nach Wurfart',`<div class="ec-phases">${ty.map(([k,[a,g]])=>`<div><span>${TYPES[k]||k}</span>${bar(g/a,1,'pos')}<b>${n0(100*g/a)} %</b><small>${g}/${a}</small></div>`).join('')}</div>`,'Wurfart laut Sportradar, sonst nach Position des Werfers')}
 ${card('Tore nach Zone',`<div class="ec-zones"><div><h3>Erzielt</h3>${zones.map(([z,n])=>`<div class="ec-line"><span>${zoneName(z)}</span><b>${n}</b></div>`).join('')}</div><div><h3>Kassiert</h3>${zAg.map(([z,n])=>`<div class="ec-line"><span>${zoneName(z)}</span><b>${n}</b></div>`).join('')}</div></div>`,'Zonen gibt es nur für Tore')}</div>`:'')+
 card('Spiele',ms.map(matchRow).join(''))+
 card('Spieler',table([['name','Spieler',(v,r)=>plink(r)],['posName','Pos.'],['games','Sp',n0,1],['s7','7S-Index',s7cell,1],['goals','Tore',n0,1],['shots','Würfe',n0,1],['quote','Quote',quoteCell,1],['ast','Assists',n0,1],['sv','Paraden',(v,r)=>r.keeper?n0(v):'–',1],['diff','Tore−xG',v=>sg(v),1]],P,'teamplayers',{sort:['s7',-1]}))}
function zoneName(z){const m={six_meter_centre:'6 m Mitte',six_meter_left:'6 m links',six_meter_right:'6 m rechts',nine_meter_centre:'9 m Mitte',nine_meter_left:'9 m links',nine_meter_right:'9 m rechts',wing_left:'Linksaußen',wing_right:'Rechtsaußen',back_court:'Fernwurf (eigene Hälfte)',unknown:'unbekannt'};return m[z]||String(z).replace(/_/g,' ')}

function playerPage(){const p0=PL[detail];if(!p0)return head('Spieler nicht gefunden','');const p=pRow(p0);
 const games=(p.s7games||[]).map(([id,v])=>({m:D.matches.find(x=>x.id===id),v,line:(D.matchStats?.[id]?.players||[]).find(l=>l[0]===p.id)})).filter(g=>g.m);
 const age=p.dob?Math.floor((Date.now()-new Date(p.dob))/3.15576e10):null;
 const facts=[['Rückennummer',p.jersey?'#'+p.jersey:null],['Position',p.posName!=='–'?p.posName:null],['Alter',age?age+' Jahre':null],['Geboren',p.dob?new Date(p.dob).toLocaleDateString('de-DE'):null],['Größe',p.height?p.height+' cm':null],['Gewicht',p.weight?p.weight+' kg':null],['Nationalität',nation(p)]].filter(f=>f[1]);
 const [last,first]=String(p.name).split(', ');
 return `<div class="sl-bar"><a class="back-link" href="#${comp}/${p.keeper?'keepers':'players'}">← ${p.keeper?'Torhüter':'Feldspieler'}</a>${starButton({comp,id:p.id,name:first?first+' '+last:p.name,team:T[p.team]?.ehfName||T[p.team]?.name||'',pos:p.keeper?'G':p.pos||''})}<a class="text-action" href="./?league=scout#aehnlich?k=${encodeURIComponent(comp+'|'+p.id)}">≈ Ähnliche Spieler</a></div><header class="ec-phead">${p.photo?`<img class="ec-photo" src="${esc(p.photo)}" alt="">`:`<div class="ec-photo ec-nophoto">${esc((first||'')[0]||'')}${esc((last||'')[0]||'')}</div>`}<div><div class="eyebrow">${esc(COMP[comp]).toUpperCase()} · ${ssn()}</div><h1>${p.jersey?`<span class="ec-bib">#${esc(p.jersey)}</span> `:''}${esc(first?first+' '+last:p.name)}</h1><p>${tlink(p.team)}${p.hbl?` · <a href="./#player/${esc(p.hbl)}">HBL-Profil</a>`:''}</p><dl class="ec-facts">${facts.map(([k,v])=>`<div><dt>${k}</dt><dd>${esc(v)}</dd></div>`).join('')}</dl></div></header>`+
 `<div class="kpis">${kpi('7S-Index',p.s7==null?'–':nf(p.s7),`${p.s7n} Spiele mit Aktion`)}${p.keeper?kpi('Paraden',n0(p.sv),`Quote ${quoteCell(p.svq)}`)+kpi('Tore verhindert',sg(p.prev),`${sg(p60(p.prev,p),2)} pro 60 Min.`)+kpi('Minuten',n0(p.kmin),`${n0(p.games)} Spiele · Gegentore/60 ${nf(p60(p.ga,p))}`):kpi('Tore',n0(p.goals),`${n0(p.shots)} Würfe · ${quoteCell(p.quote)}`)+kpi('Assists',n0(p.ast),`${nf(p.apg)} pro Spiel`)+kpi('Tore−xG',sg(p.diff),`xG ${nf(p.xg)}`)}</div>`+
 card('Spielerradar',`<div class="ec-radar">${radarFor(p)}</div>`,'Perzentilrang gegen '+(p.keeper?'alle Torhüter im Wettbewerb, mindestens 120 Minuten':'dieselbe Position im Wettbewerb, mindestens 3 Einsätze'))+card('Spiel für Spiel',`<div class="table-scroll"><table class="ec-table"><thead><tr><th>Spiel</th><th class="num">7S</th>${p.keeper?'<th class="num">Paraden</th><th class="num">Gegentore</th>':'<th class="num">Tore/Würfe</th><th class="num">Assists</th><th class="num">Techn. F.</th><th class="num">Ballgew.</th>'}</tr></thead><tbody>${games.map(g=>{const opp=g.m.home===p.team?g.m.away:g.m.home,l=g.line||[];return `<tr><td><a class="ec-link" href="#${comp}/match/${g.m.id}">${g.m.home===p.team?'vs':'@'} ${esc(tname(opp))} · ${g.m.home===p.team?g.m.hs+':'+g.m.as:g.m.as+':'+g.m.hs}</a></td><td class="num">${s7cell(g.v)}</td>${p.keeper?`<td class="num">${l[9]??'–'}</td><td class="num">${l[10]??'–'}</td>`:`<td class="num">${l[2]??'–'}/${l[3]??'–'}</td><td class="num">${l[4]??'–'}</td><td class="num">${l[5]??'–'}</td><td class="num">${l[6]??'–'}</td>`}</tr>`}).join('')}</tbody></table></div>`,'7S-Index je Spiel: 50 bis 100, wie beim HBL-HPI')}


// ------------------------------------------------------------------ Spielerradar (Perzentile gegen gleiche Position im Wettbewerb)
const RF=[['7S-Index',p=>p.s7,'index',1],['Tore gesamt',p=>p.goals,'count',1],['Tore / Spiel',p=>p.goals/p.games,'count',1],['Wurfquote',p=>p.shots>=5?p.quote:null,'rate',1],
 ['Feldtore gesamt',p=>p.fg,'count',1],['Feldtore / Spiel',p=>p.fg/p.games,'count',1],['7m-Tore gesamt',p=>p.m7,'count',1],['7m-Tore / Spiel',p=>p.m7/p.games,'count',1],
 ['xG gesamt',p=>p.shots?p.xg:null,'count',1],['xG / Spiel',p=>p.shots?p.xg/p.games:null,'count',1],['Tore − xG gesamt',p=>p.diff,'count',1],['Tore − xG / Spiel',p=>p.diff==null?null:p.diff/p.games,'count',1],
 ['Assists gesamt',p=>p.ast,'count',1],['Assists / Spiel',p=>p.ast/p.games,'count',1],['Ballgewinne / Spiel',p=>p.st/p.games,'count',1],['Blocks / Spiel',p=>p.bl/p.games,'count',1],
 ['Techn. Fehler gesamt ↓',p=>p.tf,'count',-1],['Techn. Fehler / Spiel ↓',p=>p.tf/p.games,'count',-1],['Zeitstrafen / Spiel ↓',p=>p.su/p.games,'count',-1]];
const p60=(v,p)=>v==null||!(p.kmin>=1)?null:60*v/p.kmin;
const RK=[['7S-Index',p=>p.s7,'index',1],['Paraden gesamt',p=>p.sv,'count',1],['Paraden / 60 Min.',p=>p60(p.sv,p),'count',1],['Paradenquote',p=>p.svq,'rate',1],
 ['Tore verhindert gesamt',p=>p.prev,'count',1],['Tore verhindert / 60 Min.',p=>p60(p.prev,p),'count',1],['Gegentore / 60 Min. ↓',p=>p60(p.ga,p),'count',-1],
 ['Assists / 60 Min.',p=>p60(p.ast,p),'count',1],['Techn. Fehler / 60 Min. ↓',p=>p60(p.tf,p),'count',-1]];
function radarFor(p){const ok_=q=>q.keeper?(q.kmin||0)>=120:q.games>=3;const all=D.players.map(pRow).filter(q=>ok_(q)&&q.keeper===p.keeper);
 let peers=p.keeper?all:all.filter(q=>q.pos===p.pos),cmp=p.keeper?'Torhüter':POS[p.pos]||'Feldspieler';
 if(!p.keeper&&(!p.pos||peers.length<8)){peers=all;cmp='alle Feldspieler'}
 const defs=p.keeper?RK:RF;
 const assessments=defs.map(([metric,fn,kind,dir])=>{const values=peers.map(fn).filter(v=>v!=null&&Number.isFinite(v)),v=fn(p),ok=ok_(p)&&v!=null&&Number.isFinite(v)&&values.length>=5;
  const mean=values.length?values.reduce((a,b)=>a+b,0)/values.length:null,sd=values.length?Math.sqrt(values.reduce((a,b)=>a+(b-mean)**2,0)/values.length):0;
  const pc=ok?midrank(v,values,dir):null;return {metric,value:v==null?null:Math.round(v*100)/100,unit:kind==='rate'?'%':'',percentile:pc,tier:ok?tierFor(pc):null,reason:!ok_(p)?(p.keeper?'Weniger als 120 Minuten':'Weniger als 3 Einsätze'):'Wert fehlt',reference:{mean,sd,n:values.length,values},definition:{direction:dir,kind}}});
 const svg=radarSVG({name:p.name,teamName:tname(p.team),positionLabel:cmp,minutes:p.keeper?Math.round(p.kmin||0):null,games:p.games,assessments,logo:logoOf(T[p.team]),updatedAt:D.fetched,gameBasis:!p.keeper,leagueName:'Sportradar · '+COMP[comp],season:COMP[comp]+' '+(D.season||'').replace(/^.*?(\d\d\/\d\d)$/,'$1')});
 return svg.replace('Ø HPI und Ø Crunchtime auf Originalskala','7S-Index auf Originalskala (50–100)').replace('Vergleich je genauer Position','Vergleich: '+esc(COMP[comp])).replace(/Spielzeitbasis unvollständig/g,'keine Einsatzminuten').replace(' · Tore gesamt = Saison','').replace('Quelle: Opel HBL','Quelle: Sportradar · '+esc(COMP[comp])).replace(' Minuten</text>',' Minuten (aus Torhüterwechseln)</text>').replace('Keine Mindestversuche.','Wurfquote ab 5 Würfen.')}

async function matchPage(){const m=D.matches.find(x=>x.id===detail);if(!m)return head('Spiel nicht gefunden','');const ms=D.matchStats?.[m.id];const done=m.status==='closed';
 let rep=null;if(m.report){try{rep=await (await fetch('data/ec/reports/'+m.id+'.json')).json()}catch(e){}}
 const ts=ms?.teams||{},a=ts[m.home]||{},b=ts[m.away]||{};
 const rows=[['Würfe','shots'],['Tore aus dem Feld','field_goals'],['7m-Tore','seven_m_goals'],['Paraden','saves'],['Assists','assists'],['Ballgewinne','steals'],['Blocks','blocks'],['Technische Fehler','technical_fouls'],['Zeitstrafen','suspensions']];
 const lines=(tid)=>(ms?.players||[]).filter(l=>l[1]===tid).map(l=>({...pRow(PL[l[0]]||{id:l[0],name:'?',stats:{}}),g:l[2],sh:l[3],a:l[4],sv:l[9],gaK:l[10],v:l[11]}));
 const pcols=[['name','Spieler',(v,r)=>plink(r)],['g','Tore',(v,r)=>`${r.g}/${r.sh}`,1],['a','Ass.',n0,1],['sv','Paraden',(v,r)=>r.keeper?n0(v):'',1],['v','7S',s7cell,1]];
 let flow='';if(rep){let h=0,a2=0;const pts=[[0,0]];for(const e of rep.timeline||[]){if(e.type==='score_change'&&e.match_clock){const [mm,ss]=e.match_clock.split(':').map(Number);h=e.home_score;a2=e.away_score;pts.push([mm+ss/60,h-a2])}}
  const W=900,H=200,mxd=Math.max(3,...pts.map(p=>Math.abs(p[1])));const x=t=>20+t/60*(W-40),y=d=>H/2-d/mxd*(H/2-15);
  flow=card('Spielverlauf',`<svg class="ec-flow" viewBox="0 0 ${W} ${H}"><line x1="20" x2="${W-20}" y1="${H/2}" y2="${H/2}" stroke="currentColor" opacity=".25"/><line x1="${x(30)}" x2="${x(30)}" y1="5" y2="${H-5}" stroke="currentColor" opacity=".2" stroke-dasharray="4 4"/><polyline fill="none" stroke="#22c55e" stroke-width="2.5" points="${pts.map(p=>x(p[0])+','+y(p[1])).join(' ')}"/><text x="24" y="16" font-size="12" fill="currentColor" opacity=".6">${esc(tname(m.home))} vorn</text><text x="24" y="${H-6}" font-size="12" fill="currentColor" opacity=".6">${esc(tname(m.away))} vorn</text></svg>`,'Tordifferenz aus Sicht des Heimteams')}
 return `<a class="back-link" href="#${comp}/matches">← Spielplan</a>`+`<div class="ec-score">${tlink(m.home)}<b>${done?m.hs+' : '+m.as:'– : –'}</b>${tlink(m.away)}</div><p class="ec-center ec-muted">${esc(stageLabel(m))} · ${date(m.date)}${m.venue?' · '+esc(m.venue):''}${done&&m.h1!=null?` · Halbzeit ${m.h1}:${m.a1}`:''}</p>`+
 (done&&ms?card('Statistik',`<div class="ec-cmp">${rows.map(([l,k])=>`<div><b>${n0(a[k])}</b><span>${l}</span><b>${n0(b[k])}</b></div>`).join('')}</div>`):'')+flow+
 (ms?`<div class="ec-grid2">${card(esc(tname(m.home)),table(pcols,lines(m.home),'mh',{nosort:1,sort:['g',-1]}))}${card(esc(tname(m.away)),table(pcols,lines(m.away),'ma',{nosort:1,sort:['g',-1]}))}</div>`:'')}

async function hblPage(){const both={};for(const k of ['cl','el']){try{both[k]=await data(k)}catch(e){}}
 const rows=[];for(const [k,d] of Object.entries(both))for(const t of d.teams.filter(t=>t.hbl&&t.games)){const r=tRow(t);rows.push({...r,comp:COMP[k],ck:k,_t:t})}
 const cols=[['name','Team',(v,r)=>`<a class="ec-link" href="#${r.ck}/team/${encodeURIComponent(r.id)}">${crest(r.id,r._t)}${esc(r.name)}</a>`],['comp','Wettbewerb'],['g','Sp',n0,1],['gf','Tore',(v,r)=>`${r.gf}:${r.ga}`,1],['gpg','Tore/Sp',f1,1],['gapg','Gegentore/Sp',f1,1],['xgd','xG-Diff./Sp',v=>sg(v),1],['quote','Wurfquote',quoteCell,1],['svq','Paradenquote',quoteCell,1],['kp','TW verhindert/Sp',v=>sg(v,2),1],['h2','2. HZ/Sp',v=>sg(v),1]];
 const pls=[];for(const [k,d] of Object.entries(both)){const TT=Object.fromEntries(d.teams.map(t=>[t.id,t]));for(const p of d.players.filter(p=>TT[p.team]?.hbl&&p.s7n>=2))pls.push({...pRow(p),teamName:TT[p.team].name,comp:COMP[k],ck:k})}
 const pc=[['name','Spieler',(v,r)=>`<a class="ec-link" href="#${r.ck}/player/${encodeURIComponent(r.id)}">${esc(r.name)}</a>`],['teamName','Team'],['comp','Wettbewerb'],['games','Sp',n0,1],['s7','7S-Index',s7cell,1],['goals','Tore',n0,1],['quote','Quote',quoteCell,1],['ast','Assists',n0,1],['sv','Paraden',(v,r)=>r.keeper?n0(v):'–',1]];
 return head('HBL-Teams in Europa','Alle Bundesligisten in Champions League und European League auf einen Blick.')+card('Teams',table(cols,rows,'hblteams',{sort:['xgd',-1]}))+card('Spieler (mind. 2 bewertete Spiele)',table(pc,pls,'hblplayers',{rank:1,sort:['s7',-1],limit:80}))}

function method(){const M=D.model||{},i=M._info||{},c=D.coverage||{};const g=k=>M[k]?`R² ${nf(M[k].r2,2)} · Abweichung ${nf(M[k].rmse,1)} Punkte · ${n0(M[k].n)} Spiele`:'–';
 return head('7S-Index & Daten','Wie die Werte im Europapokal entstehen und wo ihre Grenzen liegen.')+
 card('Was der 7S-Index ist',`<div class="ec-text"><p>Der 7S-Index ist ein eigener Leistungswert nach dem Vorbild des HBL-HPI. Die HBL veröffentlicht den HPI nur für die Bundesliga; für den Europapokal gibt es ihn nicht.</p>
 <p>Der HPI ist intern eine Punktesumme aus bewerteten Spielaktionen, die je Spiel auf 50 bis 100 umgerechnet wird. Der 7S-Index bildet diese Punkte aus den Sportradar-Spielerstatistiken nach: Feldtore, 7m-Tore, Fehlwürfe, Assists, technische Fehler, Ballgewinne, Blocks, Zeitstrafen und rote Karten, bei Torhütern Paraden, Gegentore und verhinderte Tore. Die Gewichte werden jede Nacht neu an den echten HPI-Werten aller HBL-Spiele der laufenden Saison geschätzt, getrennt für Außen, Rückraum, Kreis und Tor.</p>
 <p>Der Saisonwert ist der Durchschnitt der Spielwerte, gezählt werden nur Spiele mit mindestens einer erfassten Aktion.</p></div>
 <div class="ec-line"><span>Außen</span><b>${g('wing')}</b></div><div class="ec-line"><span>Rückraum</span><b>${g('back')}</b></div><div class="ec-line"><span>Kreis</span><b>${g('pivot')}</b></div><div class="ec-line"><span>Torhüter</span><b>${g('keeper')}</b></div><div class="ec-line"><span>Feldspieler ohne bekannte Position</span><b>${g('field')}</b></div>
 <div class="ec-line"><span>Saisonwerte HBL: 7S-Index gegen HPI</span><b>Korrelation ${nf(i.saison_r,2)} · Abweichung ${nf(i.saison_rmse,1)} Punkte · ${n0(i.spieler)} Spieler</b></div>`,'Gütewerte der Kalibrierung auf HBL-Spiele')+
 card('Daten und Grenzen',`<div class="ec-text"><ul><li>Quelle: Sportradar (Spielplan, Ergebnisse, Tabellen, Spieler- und Teamstatistiken je Spiel, Spielverläufe).</li><li>Spielverläufe vorhanden: ${n0(c.reports)} von ${n0(c.closed)} beendeten Spielen. Position bekannt: ${n0(c.positions)} von ${n0(c.players)} Spielern.</li><li>Keine Einsatzminuten: Werte stehen pro Spiel, nicht pro 60 Minuten.</li><li>xG: Quoten je Wurfart aus der HBL-Saison. Sportradar erfasst die Wurfart nur bei einem Teil der Würfe; der Rest wird nach Position des Werfers eingeordnet, ohne bekannte Position mit der Durchschnittsquote aller Würfe ohne Wurfart. Das xG ist deshalb gröber als in der HBL.</li><li>Torzonen gibt es nur für Tore, nicht für Fehlwürfe.</li><li>Technische Fehler: Ballfehler laut Sportradar-Statistik.</li></ul></div>`)}

// ------------------------------------------------------------------ Steuerung
function mobileNav(){const root=$('#quick-nav');if(!root)return;const cur=['team'].includes(section)?'teams':section==='player'?(PL[detail]?.keeper?'keepers':'players'):section==='match'?'matches':section;
 const groups=[['Spiele',['matches','standings']],['Teams',['teams','hbl']],['Spieler',['players','keepers']],['Mehr',['method']]];
 root.innerHTML=`<a class="bottom-tab" href="#${comp}/overview" ${cur==='overview'?'aria-current="page"':''}>${uiIcon('grid')}<span>Start</span></a>`+groups.map(([title,ids],i)=>`<div class="bottom-group"><button type="button" class="bottom-tab" data-bg aria-expanded="false" ${ids.includes(cur)?'data-current-group':''}>${uiIcon({Spiele:'calendar',Teams:'teams',Spieler:'person',Mehr:'grid'}[title])}<span>${title}</span></button><div class="bottom-items" hidden><strong>${title}</strong>${ids.map(id=>`<a href="#${comp}/${id}" ${id===cur?'aria-current="page"':''}><span>${NAV.find(n=>n[0]===id)[1]}</span></a>`).join('')}${title==='Mehr'?Object.entries(COMP).map(([k,l])=>`<a href="#${k}/overview" ${k===comp?'aria-current="page"':''}><span>${l}</span></a>`).join('')+'<a href="./?league=scout"><span>Spielersuche</span></a><a href="./?league=scout#shortlist"><span>Shortlist</span></a><a href="./"><span>Zur Opel HBL</span></a>':''}</div></div>`).join('');
 const close=()=>root.querySelectorAll('[data-bg]').forEach(b=>{b.setAttribute('aria-expanded','false');b.nextElementSibling.hidden=true});
 root.onclick=e=>{const b=e.target.closest('[data-bg]');if(b){const o=b.getAttribute('aria-expanded')==='false';close();b.setAttribute('aria-expanded',String(o));b.nextElementSibling.hidden=!o}else if(e.target.closest('a'))close()}}
async function render(){const title=section==='team'?T[detail]?.name:section==='player'?PL[detail]?.name:section==='match'?'Spiel':NAV.find(n=>n[0]===section)?.[1];
 $('#crumb').textContent=`${COMP[comp]} · ${title||''}`;$('#league-crumb').textContent='EUROPAPOKAL';
 $('#nav').innerHTML=`<div class="ec-compswitch">${Object.entries(COMP).map(([k,l])=>`<a href="#${k}/${['team','player','match'].includes(section)?'overview':section}" class="${k===comp?'active':''}">${l}</a>`).join('')}</div>`+NAV.map(([k,l])=>`<a href="#${comp}/${k}" class="${section===k||(section==='team'&&k==='teams')||(section==='player'&&k===(PL[detail]?.keeper?'keepers':'players'))||(section==='match'&&k==='matches')?'active':''}">${l}</a>`).join('');
 mobileNav();
 const html=section==='team'?teamPage():section==='player'?playerPage():section==='match'?await matchPage():section==='matches'?matches():section==='standings'?standings():section==='teams'?teams():section==='players'?players():section==='keepers'?players(true):section==='hbl'?await hblPage():section==='method'?method():overview();
 $('#main').innerHTML=html+`<div class="overview-source"><span>Daten: Sportradar · Stand ${D.fetched?new Date(D.fetched).toLocaleString('de-DE',{timeZone:'Europe/Berlin',day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit'}):''}</span><a href="#${comp}/method">7S-Index & Datenumfang →</a></div>`;
 document.title=`${title||''} · ${COMP[comp]} · 7Scouting`;bind()}
function bind(){
 $('#main').querySelectorAll('[data-sort]').forEach(th=>th.onclick=()=>{const [id,k]=th.dataset.sort.split('|');const cur=st.sort[id];st.sort[id]=[k,cur&&cur[0]===k?-cur[1]:-1];render()});
 $('#main').querySelectorAll('[data-filter]').forEach(el=>{const ev=el.tagName==='INPUT'?'change':'change';el.addEventListener(ev,()=>{const k=el.dataset.filter;st[k]=k==='min'?+el.value:el.value;render()})});
 $('#main').querySelectorAll('[data-table]').forEach(b=>b.onclick=()=>{st.table=b.dataset.table;render()})}
async function route(){const parts=location.hash.slice(1).split('/');let c=parts[0];if(!COMP[c]){c=comp;parts.unshift(c)}
 if(c!==comp){st.team='';st.pos=''}comp=c;section=parts[1]||'overview';detail=decodeURIComponent(parts[2]||'');
 try{D=await data(comp)}catch(e){$('#main').innerHTML=`<div class="notice">${esc(e.message)}</div>`;return}
 T=Object.fromEntries(D.teams.map(t=>[t.id,t]));PL=Object.fromEntries(D.players.map(p=>[p.id,p]));
 const stamp=D.fetched?new Date(D.fetched).toLocaleDateString('de-DE',{timeZone:'Europe/Berlin',day:'numeric',month:'long',year:'numeric'}):'';if($('#sidebar-date'))$('#sidebar-date').textContent=stamp;const sn=document.querySelector('.topbar .snapshot');if(sn)sn.textContent='DATENSTAND · '+(D.fetched?new Date(D.fetched).toLocaleDateString('de-DE',{timeZone:'Europe/Berlin'}):'');await render();window.scrollTo({top:0})}
export async function startEC(){const css=document.createElement('link');css.rel='stylesheet';css.href='ec.css';document.head.append(css);document.body.classList.add('ec-app');
 $('#league-switch').value='ec';$('#league-label').textContent='EUROPAPOKAL';$('#refresh-data')?.setAttribute('hidden','');
 window.addEventListener('hashchange',route);await route()}
