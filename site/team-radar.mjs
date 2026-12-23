import {midrank,tierFor,TIERS} from './benchmarks.mjs';
import {teamScoreMethod} from './match-team-score.mjs?v=hbl-115';

const groups = {
  'Teamprofil': ['goals','conceded','shootPct','assists','savePct','errors'],
  'Torarten': ['wingGoals','pivotGoals','nineGoals','breakthroughGoals','fastGoals','sevenGoals'],
  'Wurfquoten': ['shootPct','wingPct','pivotPct','ninePct','breakthroughPct','fastPct','sevenPct'],
  'Abwehr & Disziplin': ['savePct','blocks','steals','suspensions','yellow','red'],
  'Spielsteuerung': ['timeoutPct','attackSeconds','directTurnoverGoals','errors','hpi','crunch']
};
const metrics = {
  goals:['Tore','Tore'], conceded:['Gegentore','Gegentore',-1], assists:['Assists','Assists'],
  fastGoals:['Gegenstoßtore','Gegenstoß'], sevenGoals:['Siebenmetertore','7 m'],
  wingGoals:['Außentore','Außen'], pivotGoals:['Kreistore','Kreis'], nineGoals:['Neunmetertore','9 m'],
  shootPct:['Wurfquote gesamt','Gesamt'], wingPct:['Wurfquote Außen','Außen'], pivotPct:['Wurfquote Kreis','Kreis'],
  ninePct:['Wurfquote aus 9 m','9 m'], fastPct:['Wurfquote Gegenstoß','Gegenstoß'], sevenPct:['Siebenmeterquote','7 m'],
  breakthroughGoals:['Tore nach Durchbrüchen','Durchbruch'], breakthroughPct:['Wurfquote nach Durchbrüchen','Durchbruch'],
  savePct:['Paradenquote','Paraden'], blocks:['Blocks','Blocks'], steals:['Steals','Steals'],
  timeoutPct:['Torerfolg nach eigener Auszeit','Auszeit'], timeoutGoals:['Tore nach eigener Auszeit je Spiel','Auszeittore'], hpi:['Ø HPI','Ø HPI'], crunch:['Ø Crunchtime','Crunchtime'],
  attackSeconds:['Ø Angriffsdauer (geschätzt)','Angriffsdauer',-1], errors:['Technische Fehler','Fehler',-1],
  directTurnoverGoals:['Direkte Gegentore nach eigenem Ballverlust','Direkte Gegentore',-1],
  suspensions:['Zeitstrafen','Zeitstrafen',-1], yellow:['Gelbe Karten','Gelb',-1], red:['Rote Karten','Rot',-1]
};
const weights = {
  shootPct:20, assists:5, conceded:15, savePct:10, steals:5, blocks:5,
  errors:15, suspensions:5, hpi:10, crunch:5, timeoutGoals:5
};
const german = new Intl.NumberFormat('de-DE',{maximumFractionDigits:1});
const fmt = value => Number.isFinite(value) ? german.format(value) : '–';
const escape = value => String(value ?? '').replace(/[<>&"']/g,c=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;',"'":'&#39;'}[c]));
const unit = key => key.endsWith('Pct') ? ' %' : key==='attackSeconds' ? ' s' : ['hpi','crunch'].includes(key) ? ' Pkt.' : ' / Spiel';
const raw = (value,key) => Number.isFinite(value) ? fmt(value)+unit(key) : 'k. A.';
function metricValue(team,key) {
  if (key === 'timeoutGoals') {
    return team.games > 0 && team.timeout?.known > 0 ? team.timeout.goals / team.games : null;
  }
  return team.metrics[key];
}
function ranked(team,key,clubs) {
  const peers = clubs.map(club => metricValue(club,key)).filter(Number.isFinite);
  return peers.length > 1 ? midrank(metricValue(team,key),peers,metrics[key][2] ?? 1) : null;
}
export function leaguePlacement(team,key,clubs) {
  const value = metricValue(team,key);
  if (!Number.isFinite(value)) return null;
  const recorded = clubs.map(club=>metricValue(club,key)).filter(Number.isFinite);
  const direction = metrics[key][2] ?? 1;
  const tolerance = 1e-9 * Math.max(1,Math.abs(value));
  const ahead = recorded.filter(peer=>(peer-value)*direction>tolerance).length;
  return {place:ahead+1,total:recorded.length};
}
const placeText = result => result ? `${result.place}. von ${result.total}` : '–';
export const teamScoreMetrics = Object.entries(weights).map(([key,weight]) => ({key,weight,label:metrics[key][0]}));
export function teamPerformance(team,clubs,keys=Object.keys(weights)) {
  const parts = keys.map(key => ({key,weight:weights[key],rank:ranked(team,key,clubs)}));
  const totalWeight = parts.reduce((sum,p)=>sum+p.weight,0);
  return {parts, score:totalWeight && parts.every(p=>Number.isFinite(p.rank))
    ? 50+parts.reduce((sum,p)=>sum+p.weight*p.rank,0)/(2*totalWeight) : null};
}
function radar(keys,values,placements,teamValues) {
  // Segment je Kennzahl: Länge = Perzentilrang im Ligavergleich, Farbe = Stufe wie in der Spielerwertung
  const cx=200, cy=152, r0=22, R=104, n=keys.length, step=2*Math.PI/n, gap=step*.12;
  const pt=(a,r)=>[cx+r*Math.cos(a), cy+r*Math.sin(a)];
  const ang=i=>i*step-Math.PI/2;
  const rad=v=>r0+(R-r0)*Math.max(0,Math.min(100,v))/100;
  const sector=(a0,a1,ri,ro)=>{const [x0,y0]=pt(a0,ri),[x1,y1]=pt(a0,ro),[x2,y2]=pt(a1,ro),[x3,y3]=pt(a1,ri),large=a1-a0>Math.PI?1:0;
    return `M${x0},${y0}L${x1},${y1}A${ro},${ro} 0 ${large} 1 ${x2},${y2}L${x3},${y3}A${ri},${ri} 0 ${large} 0 ${x0},${y0}Z`};
  const rings=[25,50,75,100].map(v=>`<circle cx="${cx}" cy="${cy}" r="${rad(v)}" fill="none" stroke="${v===50?'#929292':'#e3e3e3'}" ${v===50?'stroke-dasharray="4 3"':''}/>`).join('');
  const scale=[0,50,100].map(v=>`<text x="${cx+3}" y="${cy-rad(v)+3}" font-size="7.5" fill="#929292">${v}</text>`).join('');
  const parts=keys.map((key,i)=>{
    const a=ang(i), a0=a-step/2+gap/2, a1=a+step/2-gap/2, v=values[i], t=tierFor(v);
    const color=t?.color||'#a0a0a0';
    const track=`<path d="${sector(a0,a1,r0,R)}" fill="#f4f4f4"/>`;
    const bar=Number.isFinite(v)?`<path d="${sector(a0,a1,r0,rad(v))}" fill="${color}" fill-opacity=".22" stroke="${color}" stroke-width="1.4"><title>${escape(metrics[key][0])} · ${raw(teamValues[i],key)} · ${placeText(placements[i])} · ${t.label}</title></path>`:'';
    const [bx,by]=pt(a,Number.isFinite(v)?Math.max(rad(v)-9,r0+10):r0+12);
    const txt=raw(teamValues[i],key).replace(' / Spiel','').replace(' Pkt.','');
    const bw=Math.max(24,txt.length*5.6+8);
    const badge=`<rect x="${bx-bw/2}" y="${by-7.5}" width="${bw}" height="15" rx="3" fill="${Number.isFinite(v)?color:'#e6e6e6'}"/><text x="${bx}" y="${by+3.4}" text-anchor="middle" font-size="9.5" font-weight="700" fill="${Number.isFinite(v)?'#fff':'#676767'}">${escape(Number.isFinite(teamValues[i])?txt:'–')}</text>`;
    const [lx,ly]=pt(a,R+16), align=lx<cx-8?'end':lx>cx+8?'start':'middle';
    const label=`<text x="${lx}" y="${ly-4}" text-anchor="${align}" dominant-baseline="middle" fill="${color}" font-size="11.5" font-weight="700">${metrics[key][1]}${metrics[key][2]===-1?' ↓':''}<tspan x="${lx}" dy="13" font-size="9.5" font-weight="600" fill="#676767">${placeText(placements[i])}</tspan></text>`;
    return track+bar+badge+label;
  }).join('');
  return `<svg viewBox="0 0 400 300" role="img" aria-label="Team-Radar im Ligavergleich">${rings}${parts}</svg>`;
}
const legend = () => `<div class="legend">${TIERS.map(t=>`<span><i style="background:${t.color}"></i>${t.label} <small>${({elite:'Top 10 %',above:'Top 10–35 %',average:'mittlere 30 %',below:'untere 10–35 %',poor:'untere 10 %'})[t.id]}</small></span>`).join('')}</div>`;
const chip = rank => {const t=tierFor(rank);return t?`<span class="chip" style="--c:${t.color}">${t.label}</span>`:''};
const options = (entries,selected) => entries.map(([k,v])=>`<option value="${escape(k)}" ${k===selected?'selected':''}>${escape(v)}</option>`).join('');
const counts = (name,value) => `<div><span>${name}</span><strong>${fmt(value)}</strong></div>`;
const styles = `
:host{display:block;color:#202020;font:inherit;--line:#e1e1e1}
*{box-sizing:border-box}h2,h3,h4,p,figure{margin:0} h2{font-size:1.3rem} h3{font-size:1rem} h4{font-size:.9rem}
section{background:#fff;border:1px solid var(--line);border-radius:14px;padding:clamp(12px,2vw,24px);margin:12px 0}
.top,.filters,.columns,.score,.numbers>div,.bars li{display:flex;gap:12px;align-items:center}
.top{justify-content:space-between;flex-wrap:wrap}.filters{flex-wrap:wrap;align-items:end}
label{display:grid;gap:4px;font-size:.76rem;font-weight:650}
select{font:inherit;font-size:1rem;color:inherit;max-width:100%;background:#fff;border:1px solid #b3b3b3;border-radius:7px;padding:8px}
p,figcaption,.hint{color:#5e5e5e;font-size:.85rem;line-height:1.55}
.columns{align-items:center;flex-wrap:wrap;margin-top:12px}.columns>*{flex:1 1 270px;min-width:0}figure{padding:4px;text-align:center} svg{width:100%;display:block;max-height:380px}.legend{display:flex;flex-wrap:wrap;justify-content:center;gap:4px 12px;margin:6px 0 4px;font-size:.72rem;color:#4b4b4b}.legend span{display:inline-flex;align-items:center;gap:5px}.legend i{width:14px;height:6px;border-radius:3px;display:inline-block}.legend small{color:#828282}.chip{display:inline-block;padding:2px 7px;border-radius:999px;font-size:.7rem;font-weight:700;color:var(--c);background:color-mix(in srgb,var(--c) 12%,#fff);border:1px solid color-mix(in srgb,var(--c) 35%,#fff);white-space:nowrap}td:nth-child(2){white-space:nowrap}@media(max-width:600px){.chip{font-size:0;width:12px;height:12px;padding:0;border-radius:50%;background:var(--c);border:0;vertical-align:middle}table{font-size:.78rem}}table{width:100%;border-collapse:collapse;font-size:.83rem;color:#242424}td,th{text-align:right;padding:7px 4px;border-bottom:1px solid var(--line);font-variant-numeric:tabular-nums}td:first-child,th:first-child{text-align:left}
thead{color:#5e5e5e} .down{color:#5e5e5e;font-size:.8rem}summary{cursor:pointer;font-weight:650;font-size:.9rem;padding:6px 0}details{margin-top:10px}details>p{margin:5px 0}a{color:#275e3b}.score{gap:18px}.score b{font-size:2rem;letter-spacing:-.05em}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(220px,100%),1fr));gap:18px;margin:14px 0}.numbers>div{justify-content:space-between;border-bottom:1px solid var(--line);font-size:.82rem;padding:6px 0}.bars{padding:0;margin:8px 0;list-style:none}.bars li{font-size:.77rem;gap:6px}.bars i{display:block;flex:1;background:#f0f0f0;height:6px;border-radius:3px;overflow:hidden}.bars b{display:block;background:#327d4e;height:100%}.bars span{width:63px}.bars strong{min-width:25px;text-align:right}.method{max-width:66ch}button{font:inherit;cursor:pointer} .duel{margin:8px 0;table-layout:fixed}.duel th:first-child,.duel td:first-child{width:40%;overflow-wrap:anywhere}.duel th{overflow-wrap:anywhere}.duel td,.duel th{vertical-align:top}@media(max-width:430px){.score{align-items:flex-start}section{padding:12px}td,th{font-size:.78rem}.filters>*{max-width:100%}}
`;
let request;
class TeamRadar extends HTMLElement {
  static observedAttributes=['team'];
  constructor() {
    super();
    this.attachShadow({mode:'open'});
    this.group='Teamprofil';
    this.shadowRoot.addEventListener('change',event=>{
      const field=event.target.dataset.field;
      if(!['club','group','keeper'].includes(field))return;
      this[field]=event.target.value;
      if(field==='club')this.keeper='';
      this.draw();
    });
  }
  attributeChangedCallback(){if(this.data&&this.isConnected)this.selectClub()}
  async connectedCallback(){
    this.shadowRoot.textContent='Teamprofil wird geladen …';
    try{
      request ??= fetch((new URLSearchParams(location.search).get('league')==='hbl2'?'data/hbl2/':'data/')+'timeline-stats.json?v=hbl-115').then(r=>{if(!r.ok)throw Error();return r.json()}).catch(e=>{request=null;throw e});
      this.data=await request;
      if(this.isConnected)this.selectClub();
    }catch{
      this.shadowRoot.innerHTML='<p>Das Teamprofil konnte nicht geladen werden.</p><button type="button">Erneut laden</button>';
      this.shadowRoot.querySelector('button').onclick=()=>this.connectedCallback();
    }
  }
  selectClub(){
    const scope=this.getAttribute('team'),d=this.data;
    this.club=scope ? d.teamMap?.[scope] || scope : this.club || (d.teams['sr:competitor:5447']?'sr:competitor:5447':Object.keys(d.teams)[0]);
    this.keeper='';
    this.draw();
  }
  draw(){
    const d=this.data, team=d.teams[this.club];
    if(!team){this.shadowRoot.textContent='Für dieses Team liegen keine zugeordneten Spielberichte vor.';return}
    const clubs=Object.values(d.teams), keys=groups[this.group];
    const ranks=keys.map(key=>ranked(team,key,clubs));
    const choices=Object.entries(d.teams).map(([id,t])=>[id,t.name]).sort((a,b)=>a[1].localeCompare(b[1],'de'));
    const placements=keys.map(key=>leaguePlacement(team,key,clubs));
    const statRows=keys.map((key,i)=>`<tr><th scope="row">${metrics[key][0]} ${metrics[key][2]===-1?'<span class="down" aria-label="niedriger ist besser">↓</span>':''}</th><td>${raw(team.metrics[key],key)}</td><td>${placeText(placements[i])}</td><td>${chip(ranks[i])}</td></tr>`).join('');
    const phases=team.phaseGoals || [], peak=Math.max(1,...phases);
    const bars=phases.map((v,i)=>`<li><span>${i*10}–${(i+1)*10} Min.</span><i><b style="width:${Math.max(0,100*v/peak)}%"></b></i><strong>${fmt(v)}</strong></li>`).join('');
    const timeout=team.timeout||{}, post=team.postSave||{}, attack=team.attack||{};
    const view=this.getAttribute('view');
    const show=section=>!view||view===section?'':'hidden';
    this.shadowRoot.innerHTML=`<style>${styles}</style><section ${show('radar')}><div class="top"><div><h2>Team-Radar</h2><p>${escape(team.name)} · ${fmt(team.games)} Spielberichte</p></div><div class="filters">${this.hasAttribute('team')?'':`<label>Verein<select data-field="club">${options(choices,this.club)}</select></label>`}<label>Kennzahlen<select data-field="group">${options(Object.keys(groups).map(x=>[x,x]),this.group)}</select></label></div></div>
      <div class="columns"><figure>${radar(keys,ranks,placements,keys.map(k=>metricValue(team,k)))}${legend()}<figcaption>Je länger das Segment, desto besser der Wert im Vergleich mit den anderen Vereinen der Liga (Perzentilrang, gestrichelt = Ligamitte). Die Farbe zeigt die Stufe wie in der Spielerwertung; sie verschiebt sich mit jedem Spieltag.</figcaption></figure>
      <div><table><thead><tr><th>Kennzahl</th><th>Teamwert</th><th>Ligaplatz</th><th>Stufe</th></tr></thead><tbody>${statRows}</tbody></table><p>↓ Kleinere Werte sind günstiger. Fehlende Werte bleiben offen.</p></div></div>
      <details><summary>Bezugsgrößen und Datenstand</summary><p class="method">${this.method()}</p></details></section>
      ${this.scoreView(show('score'))}
      <section ${show('phases')}><h3>Angriffsphasen</h3><div class="grid"><div><h4>Tore nach Spielzeit</h4><ul class="bars">${bars}</ul></div><div><h4>Nach eigener Auszeit</h4><div class="numbers">${counts('Torerfolge',timeout.goals)}${counts('Auswertbare Auszeiten',timeout.known)}${counts('Ausgang offen',timeout.unknown)}</div><p>${raw(team.metrics.timeoutPct,'timeoutPct')} Torerfolg in auswertbaren Situationen.</p></div><div><h4>Nach eigener Parade</h4><div class="numbers">${counts('Nächstes Tor selbst erzielt',post.goalsFor)}${counts('Nächstes Tor kassiert',post.goalsAgainst)}${counts('Ausgang offen',post.unresolved)}</div></div><div><h4>Ø Angriffsdauer</h4><div class="numbers">${counts('Sekunden',team.metrics.attackSeconds)}${counts('Messbare Angriffe',attack.count)}</div></div></div>
      ${this.duels(team)}</section>`;
  }
  scoreView(hidden){
    const d=this.data, ts=d.teamScores, team=d.teams[this.club];
    if(!ts?.teams?.[this.club])return `<section ${hidden}><h3>Team-Score</h3><p>Für dieses Team liegt noch kein Team Score vor.</p></section>`;
    const own=ts.teams[this.club], all=Object.values(ts.teams).map(t=>t.score), place=1+all.filter(v=>v>own.score+1e-9).length;
    const names=Object.fromEntries(Object.entries(d.teams).map(([id,t])=>[id,t.name]));
    const parts=[['offA','Angriff · Tore je Angriff, gegnerbereinigt'],['defA','Abwehr · Gegentore je Gegenangriff, gegnerbereinigt'],['hpi','HPI der eingesetzten Spieler'],['savePct','Paradenquote'],['tovRate','Ballverluste je Angriff'],['stealRate','Ballgewinne je Gegenangriff']];
    const w=ts.method.weights, sign=v=>(Math.round(v*10)>0?'+':'')+fmt(Math.round(v*10)/10||0);
    const rows=parts.filter(([k])=>Number.isFinite(own.parts[k])).map(([k,l])=>({k,l,v:own.parts[k]}));
    const list=(title,items)=>`<div><h4>${title}</h4><ul>${items.slice(0,3).map(p=>`<li>${p.l.split(' · ')[0]} · ${sign(p.v)} Pkt.</li>`).join('')||'<li>Kein Beitrag in dieser Richtung.</li>'}</ul></div>`;
    const games=Object.values(ts.games).flatMap(g=>[g.home,g.away]).filter(g=>g.team===this.club).sort((a,b)=>a.round-b.round);
    const val=(k,v)=>!Number.isFinite(v)?'–':k==='savePct'||k==='hpi'?fmt(Math.round(v*10)/10)+(k==='savePct'?' %':''):k==='tovRate'||k==='stealRate'?fmt(Math.round(v*1000)/10)+' %':v.toLocaleString('de-DE',{minimumFractionDigits:2,maximumFractionDigits:2})+' Tore';
    return `<section ${hidden}><div class="score"><b>${fmt(own.score)}</b><div><h3>Team-Score · ${escape(team?.name||'')}</h3><p>Platz ${place} von ${all.length} · Mittel aus ${own.games} Spielen auf einer Skala von 50 bis 100. Ein Spiel im Ligamittel aller Kennzahlen ergibt ${fmt(ts.method.median)} Punkte.</p></div></div>
      <div class="grid">${list('Hebt den Score',rows.filter(p=>p.v>0).sort((a,b)=>b.v-a.v))}${list('Drückt den Score',rows.filter(p=>p.v<0).sort((a,b)=>a.v-b.v))}</div>
      <table><thead><tr><th>Bestandteil</th><th>Gewicht</th><th>Teamwert</th><th>Beitrag</th></tr></thead><tbody>${rows.map(p=>`<tr><th scope="row">${p.l}</th><td>${Math.abs(w[p.k])} %</td><td>${p.k==='offA'||p.k==='defA'?val(p.k,own.values[p.k]):val(p.k,own.values[p.k])}</td><td>${sign(p.v)}</td></tr>`).join('')}</tbody></table>
      <details><summary>Team Score je Spiel</summary><table><thead><tr><th>Spieltag</th><th>Gegner</th><th>Ergebnis</th><th>Score</th></tr></thead><tbody>${games.map(g=>`<tr><td>${g.round}.</td><th scope="row">${escape(names[g.opp]||'')}</th><td>${g.result.join(':')}</td><td>${fmt(g.score)}</td></tr>`).join('')}</tbody></table></details>
      <details><summary>Gewichte und Berechnung</summary><p class="method">${escape(teamScoreMethod(ts.method))} Der Saisonwert ist das Mittel der Spielwerte. Beitrag = Punkte gegenüber einem Spiel im Ligamittel.</p></details></section>`;
  }
  method(){
    return 'Die Teamwerte stammen aus den zugeordneten Spielberichten sowie dem HBL-Datenbestand. Ereignishäufigkeiten sind je Spiel angegeben. Quoten verwenden die zuordenbaren Versuche. Für die Durchbruchquote zählen die als Durchbruch markierten Würfe der erfassten Spielberichte. Die Angriffsdauer ist aus Zeitabständen zwischen Ereignissen geschätzt. HPI und Crunchtime verwenden die verfügbaren Spielerwerte. Der Ligaplatz berücksichtigt je Kennzahl die Teams mit einem verfügbaren Wert. Bei Gleichstand teilen sich Teams den Platz.';
  }
  duels(team){
    const name=id=>{const p=this.data.players?.[id];return (typeof p==='string'?p:p?.name) || id};
    const keepers=Object.entries(team.duels||{}).map(([id,shooters])=>[id,name(id),shooters]).sort((a,b)=>a[1].localeCompare(b[1],'de'));
    if(!keepers.length)return '<h4>Torwartduelle</h4><p>Es liegen keine zugeordneten Duelle vor.</p>';
    const [id,,shooters]=keepers.find(([id])=>id===this.keeper)||keepers[0];
    const rows=Object.entries(shooters).map(([id,s])=>({...s,name:name(id)})).sort((a,b)=>b.saves-a.saves || b.goals-a.goals || a.name.localeCompare(b.name,'de'));
    return `<details ${this.keeper?'open':''}><summary>Torwartduelle nach Anzahl der Paraden</summary><label>Torhüter<select data-field="keeper">${options(keepers,id)}</select></label><table class="duel"><thead><tr><th>Werfer</th><th>Paraden</th><th>Gegentore</th><th>Quote</th></tr></thead><tbody>${rows.map(s=>`<tr><th scope="row">${escape(s.name)}</th><td>${fmt(s.saves)}</td><td>${fmt(s.goals)}</td><td>${raw(s.saves+s.goals ? 100*s.saves/(s.saves+s.goals):null,'savePct')}</td></tr>`).join('')}</tbody></table><p>Die Quote bezieht sich auf die diesem Werfer und Torhüter zugeordneten Tore und Paraden.</p></details>`;
  }
}
if(!customElements.get('team-radar'))customElements.define('team-radar',TeamRadar);
